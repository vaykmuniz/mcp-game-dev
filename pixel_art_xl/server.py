"""Local Streamable HTTP MCP entry point."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from time import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

import numpy as np
from dotenv import load_dotenv
from fastmcp import FastMCP
from fastmcp.utilities.types import Image as MCPImage
from pydantic import Field

from .engine import Engine
from .images import BACKGROUND_TOLERANCE, normalize, palette_colors, png_bytes, read_image, remove_background as clear_background, save
from .weights import ROOT

load_dotenv(ROOT / ".env")
mcp = FastMCP("pixel-art-xl")
engine = Engine()
worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sdxl")
JOB_DIR = ROOT / ".pixel-workspace" / "sprite-jobs"
_sprite_jobs = {}
_sprite_job_tasks = set()
Size = Annotated[int, Field(ge=1, le=256)]
Sampler = Literal["euler", "lcm"]
Seed = Annotated[int, Field(ge=0, lt=2**53)]
Steps = Annotated[int, Field(ge=1, le=60)]
Guidance = Annotated[float, Field(ge=1, le=15)]
Lora = Annotated[float, Field(ge=0, le=2)]
Strength = Annotated[float, Field(gt=0, le=1)]
Palette = str | list[str]
ArtisticReduction = Literal["contour", "nearest", "pixeloe"]
AssetType = Literal["sprite", "tile", "texture", "scene", "ui"]


async def _render(options):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(worker, partial(engine.render, **options))


def _save_sprite_job(job):
    JOB_DIR.mkdir(parents=True, exist_ok=True)
    path = JOB_DIR / f"{job['job_id']}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(job, ensure_ascii=False))
    temporary.replace(path)


async def _run_sprite_job(job_id, options):
    job = _sprite_jobs[job_id]
    job["status"] = "running"
    _save_sprite_job(job)
    try:
        result = (await _render(options))[0]
        job.update(status="completed", result=result)
    except Exception as exc:
        job.update(status="failed", error=str(exc))
    finally:
        _save_sprite_job(job)


def _queue_sprite_job(options):
    job_id = str(uuid4())
    job = {"job_id": job_id, "status": "queued", "created_at": time()}
    _sprite_jobs[job_id] = job
    _save_sprite_job(job)
    task = asyncio.create_task(_run_sprite_job(job_id, options))
    _sprite_job_tasks.add(task)
    task.add_done_callback(_sprite_job_tasks.discard)
    return {"job_id": job_id, "status": job["status"]}


@mcp.tool
async def generate_sprite(
    prompt: str, negative_prompt: str | None = None, width: Size | None = None, height: Size | None = None,
    reference_image: str | None = None, seed: Seed | None = None,
    steps: Steps | None = None, guidance_scale: Guidance | None = None, lora_strength: Lora | None = None,
    output_path: str | None = None, profile: str | None = None, sampler: Sampler = "euler",
    transparent: bool | None = None, asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Use the supplied prompt verbatim with SDXL and Pixel Art XL by default. Width and height set proportions. Returns the native .original.png unless postprocessing is requested."""
    options = locals().copy()
    return (await _render(options))[0]


@mcp.tool
async def start_sprite_job(
    prompt: str, negative_prompt: str | None = None, width: Size | None = None,
    height: Size | None = None,
    reference_image: str | None = None, seed: Seed | None = None,
    steps: Steps | None = None, guidance_scale: Guidance | None = None,
    lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler",
    transparent: bool | None = None, asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Start sprite generation in the background and return a job ID immediately.

    Poll get_sprite_job with this ID. The generation continues if its HTTP client
    disconnects or the frontend is closed.
    """
    options = locals().copy()
    return _queue_sprite_job(options)


@mcp.tool
async def start_edit_sprite_job(
    source: str, prompt: str, strength: Strength = 0.4,
    negative_prompt: str | None = None, width: Size | None = None,
    height: Size | None = None,
    seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None,
    output_path: str | None = None, profile: str | None = None,
    sampler: Sampler = "euler", transparent: bool | None = None,
    asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Start image-to-image editing in the background and return a job ID."""
    options = locals().copy()
    sprite_size = read_image(source).size
    for index, key in enumerate(("width", "height")):
        if options[key] is None and 1 <= sprite_size[index] <= 256:
            options[key] = sprite_size[index]
    return _queue_sprite_job(options)


@mcp.tool
def get_sprite_job(job_id: str) -> dict:
    """Return the status and result for a background sprite generation job."""
    try:
        normalized_id = str(UUID(job_id))
    except ValueError as exc:
        raise ValueError("Invalid sprite job ID.") from exc
    job = _sprite_jobs.get(normalized_id)
    if job is None:
        path = JOB_DIR / f"{normalized_id}.json"
        if not path.is_file():
            raise ValueError("Sprite job not found.")
        job = json.loads(path.read_text())
        if job.get("status") in {"queued", "running"}:
            job.update(status="interrupted", error="Pixel Art XL restarted before this job completed.")
            _save_sprite_job(job)
        _sprite_jobs[normalized_id] = job
    return job


@mcp.tool
async def generate_artistic_sprite(
    prompt: str,
    negative_prompt: str | None = None,
    seed: Seed | None = None,
    width: Annotated[int, Field(ge=32, le=256)] = 64,
    height: Annotated[int, Field(ge=32, le=256)] = 64,
    steps: Steps = 40,
    guidance_scale: Guidance = 5.5,
    lora_strength: Lora = 1.1,
    sampler: Sampler = "euler",
    reduction_method: ArtisticReduction = "nearest",
    reference_image: str | None = None,
    reference_strength: Strength | None = None,
    output_path: str | None = None,
    profile: str = "diagnostic-benchmark-64",
    asset_type: AssetType = "sprite",
    postprocess: bool = False,
) -> dict:
    """Generate a character/creature using the benchmark settings.

    The benchmark defaults are applied automatically. Failed composition/alpha/
    contrast screens are retained under outputs/diagnostics and never published
    to the requested final path. Human visual review is still required.
    """
    hardware = engine._hardware()
    if hardware.device != "cuda":
        raise RuntimeError("The experimental artistic profile requires CUDA; start the MCP with PIXEL_ART_XL_DEVICE=cuda.")
    if hardware.native_resolution != 1024:
        raise RuntimeError("The benchmark profile requires PIXEL_ART_XL_NATIVE_RESOLUTION=1024; restart the MCP with that setting.")
    options = {
        "prompt": prompt, "negative_prompt": negative_prompt, "seed": seed,
        "width": width, "height": height, "steps": steps,
        "guidance_scale": guidance_scale, "lora_strength": lora_strength,
        "sampler": sampler, "transparent": None, "profile": profile,
        "reference_image": reference_image,
        "reference_strength": reference_strength, "output_path": output_path,
        "reduction_method": reduction_method, "publication_gate": postprocess,
        "postprocess": postprocess, "asset_type": asset_type,
        "require_no_truncation": True,
    }
    result = (await _render(options))[0]
    result["profile"] = profile
    result["publication_status"] = result["validation"]["status"] if result["validation"] else "raw_original"
    result["native_resolution_required"] = 1024
    return result


@mcp.tool
async def generate_variations(
    prompt: str, count: Annotated[int, Field(ge=2, le=8)] = 4, negative_prompt: str | None = None,
    width: Size | None = None, height: Size | None = None,
    reference_image: str | None = None, seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler", transparent: bool | None = None,
    asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Generate independent alternatives. A seed starts a sequence, and filenames receive numbered suffixes."""
    options = locals().copy()
    return {"variations": await _render(options)}


@mcp.tool
async def edit_sprite(
    source: str, prompt: str, strength: Strength = 0.4, negative_prompt: str | None = None,
    width: Size | None = None, height: Size | None = None,
    seed: Seed | None = None, steps: Steps | None = None, guidance_scale: Guidance | None = None,
    lora_strength: Lora | None = None, output_path: str | None = None, profile: str | None = None,
    sampler: Sampler = "euler", transparent: bool | None = None,
    asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Edit with SDXL image-to-image. Lower strength retains more of the input sprite."""
    options = locals().copy()
    sprite_size = read_image(source).size
    for index, key in enumerate(("width", "height")):
        if options[key] is None and 1 <= sprite_size[index] <= 256:
            options[key] = sprite_size[index]
    return (await _render(options))[0]


@mcp.tool
async def edit_sprite_region(
    source: str, mask_image: str, prompt: str, strength: Strength = 0.65, negative_prompt: str | None = None,
    seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler", transparent: bool | None = None,
    asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Inpaint a region. Use a same-size mask with white selected or nontransparent selected. Outside RGBA is exact."""
    options = locals().copy()
    return (await _render(options))[0]


@mcp.tool
async def generate_from_reference(
    prompt: str, reference_image: str | None = None, reference_strength: Strength | None = None,
    negative_prompt: str | None = None, width: Size | None = None, height: Size | None = None,
    seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler", transparent: bool | None = None,
    asset_type: AssetType = "sprite", postprocess: bool = False,
    reduction_method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "nearest",
) -> dict:
    """Condition SDXL with IP-Adapter Plus using a supplied image or the project's reference images."""
    options = locals().copy()
    from .profiles import load_profile
    if not reference_image and not load_profile(profile).reference_images:
        raise ValueError("Supply reference_image or a profile with reference_images.")
    return (await _render(options))[0]


@mcp.tool
def normalize_pixel_grid(
    source: str, width: Size, height: Size, output_path: str | None = None,
) -> dict:
    """Detect the source lattice and sample representative foreground colors for the target grid."""
    image, grid = normalize(read_image(source), width, height)
    return {"path": save(image, output_path, "grid"), "width": width, "height": height, "grid": grid}


@mcp.tool
def remove_background(
    source: str, output_path: str | None = None, asset_type: AssetType = "sprite",
    tolerance: Annotated[int, Field(ge=0, le=100)] = BACKGROUND_TOLERANCE,
    background_color: str | None = None,
) -> dict:
    """Remove a flat frame-connected sprite background. Tiles and textures are always kept opaque."""
    if asset_type in {"tile", "texture"}:
        raise ValueError("Background removal is disabled for tiles and textures.")
    image = clear_background(read_image(source), tolerance, background_color)
    return {"path": save(image, output_path, "transparent"), "transparent_pixels": image.getchannel("A").histogram()[0]}


@mcp.tool
def view_sprite(source: str, scale: Annotated[int, Field(ge=1, le=16)] = 1) -> MCPImage:
    """Return actual PNG content. Use nearest-neighbor scale to examine small sprites."""
    from PIL import Image
    image = read_image(source)
    if max(image.size) * scale > 2048:
        raise ValueError("Choose a scale that keeps the preview within 2048 pixels.")
    if scale > 1:
        image = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
    return MCPImage(data=png_bytes(image), format="png")


@mcp.tool
async def get_model_info() -> dict:
    """Report configured and loaded models, local hardware, capabilities, and memory usage."""
    from .weights import REVISION
    result = await asyncio.to_thread(engine.info)
    result["model_revisions"] = REVISION
    result["recommended_artistic_profile"] = "diagnostic-benchmark-64"
    result["available_samplers"] = ["euler", "lcm"]
    return result


@mcp.tool
def list_generation_profiles() -> dict:
    """List reusable profiles while preserving legacy profiles."""
    from .profiles import Profile
    profiles = {}
    for path in sorted((ROOT / "profiles").glob("*.json")):
        if path.stem.endswith("-identity"):
            continue
        config = Profile.model_validate_json(path.read_text())
        profiles[path.stem] = {"width": config.width, "height": config.height,
                               "lora_strength": config.lora_strength,
                               "reference_strength": config.reference_strength,
                               "reference_images": config.reference_images}
    return {"recommended_for_characters_and_creatures": "diagnostic-benchmark-64", "profiles": profiles}


@mcp.tool
def screen_artistic_sprite(source: str, width: Annotated[int, Field(ge=1, le=256)] = 128,
                           height: Annotated[int, Field(ge=1, le=256)] = 128) -> dict:
    """Screen a sprite for dimensions, transparency, margins, contrast and disconnected subjects."""
    from .art_validation import validate_artistic_sprite
    return validate_artistic_sprite(read_image(source), width, height)


@mcp.tool
def analyze_sprite_collection(refresh: bool = False) -> dict:
    """Inventory the curated Neuronio collection, separating sprite candidates and documents."""
    from .collection import inventory, identity
    if refresh:
        inventory.cache_clear()
    return {"identity": identity(), "inventory": inventory()}


@mcp.tool
def find_sprite_references(category: str | None = None, query: str = "", limit: Annotated[int, Field(ge=1, le=16)] = 4) -> dict:
    """Find curated sprite PNGs by category: character, creature, building, boss, icon or environment."""
    from .collection import references
    return {"references": references(category, query, limit), "category": category, "query": query}


async def _style_generate(prompt, category, references, source, mode, count, seed, width, height, strength, reference_strength, sampler, output_path, asset_type="sprite", postprocess=False):
    from .collection import references as find_references, identity
    if not prompt.strip():
        raise ValueError("Describe the requested asset.")
    if mode not in ("ip_adapter", "img2img"):
        raise ValueError("mode must be ip_adapter or img2img")
    if mode == "img2img" and not source:
        raise ValueError("img2img requires a source PNG.")
    chosen = references if references is not None else [r['path'] for r in find_references(category, prompt, 2)]
    if not chosen:
        raise ValueError("No references found; provide PNG references or choose a supported category.")
    if len(chosen) > 4:
        raise ValueError("Supply at most four references.")
    for name in chosen:
        read_image(name)
    art = identity()
    category_style = art['observations'].get(category or '', '')
    styled_prompt = f"{prompt.strip()}, {category_style}" if category_style else prompt.strip()
    options = dict(prompt=styled_prompt, profile='neuronio',
                   width=width, height=height, seed=seed, count=count, sampler=sampler,
                   output_path=output_path,
                   source=source if mode == 'img2img' else None, strength=strength,
                   reference_images=chosen if mode == 'ip_adapter' else [], reference_strength=reference_strength,
                   asset_type=asset_type, postprocess=postprocess, reduction_method="nearest")
    result = await _render(options)
    for item in result:
        item.update(style_references=chosen, category=category, reference_mode=mode)
    return {"variations": result}


@mcp.tool
async def generate_style_consistent_sprite(prompt: str, category: str = "character", references: list[str] | None = None,
        mode: Literal["ip_adapter", "img2img"] = "ip_adapter", source: str | None = None, seed: Seed | None = None,
        width: Size = 32, height: Size = 48, strength: Strength = 0.4, reference_strength: Strength = 0.5,
        sampler: Sampler = "euler", output_path: str | None = None, asset_type: AssetType = "sprite",
        postprocess: bool = False) -> dict:
    """Generate a sprite using curated references and category styling."""
    return (await _style_generate(prompt, category, references, source, mode, 1, seed, width, height, strength, reference_strength, sampler, output_path, asset_type, postprocess))['variations'][0]


@mcp.tool
async def generate_sprite_from_reference(prompt: str, references: list[str], mode: Literal["ip_adapter", "img2img"] = "ip_adapter",
        source: str | None = None, category: str = "character", seed: Seed | None = None, width: Size = 32,
        height: Size = 48, strength: Strength = 0.4, reference_strength: Strength = 0.5,
        sampler: Sampler = "euler", output_path: str | None = None, asset_type: AssetType = "sprite",
        postprocess: bool = False) -> dict:
    """Generate from selected visual references; img2img also requires source."""
    if not references:
        raise ValueError("Supply at least one reference.")
    return (await _style_generate(prompt, category, references, source, mode, 1, seed, width, height, strength, reference_strength, sampler, output_path, asset_type, postprocess))['variations'][0]


@mcp.tool
async def generate_sprite_variations(source: str, prompt: str, count: Annotated[int, Field(ge=2, le=8)] = 4,
        references: list[str] | None = None, category: str = "character", seed: Seed | None = None,
        width: Size = 32, height: Size = 48, strength: Strength = 0.4, sampler: Sampler = "euler",
        output_path: str | None = None, asset_type: AssetType = "sprite", postprocess: bool = False) -> dict:
    """Generate reproducible img2img variations of an existing character."""
    return await _style_generate(prompt, category, references or [source], source, 'img2img', count, seed, width, height, strength, 0.5, sampler, output_path, asset_type, postprocess)


@mcp.tool
def pixel_perfect_downscale(source: str, width: Size, height: Size, method: Literal["nearest", "contour", "dominant", "grid", "pixeloe"] = "grid",
        cleanup_isolated: bool = False, remove_flat_background: bool = False,
        quantize_colors: Annotated[int | None, Field(ge=2, le=256)] = None,
        pixeloe_thickness: Annotated[int, Field(ge=0, le=8)] = 3,
        asset_type: AssetType = "sprite", output_path: str | None = None) -> dict:
    """Reduce a PNG without color quantization by default; adaptive quantization is optional."""
    from .collection import downscale
    image = read_image(source)
    if remove_flat_background:
        if asset_type in {"tile", "texture"}:
            raise ValueError("Background removal is disabled for tiles and textures.")
        image = clear_background(image)
    result, grid = downscale(image, width, height, method, cleanup_isolated, quantize_colors, pixeloe_thickness)
    from .quality import color_fidelity
    return {"path": save(result, output_path, 'downscaled'), "width": width, "height": height,
            "method": method, "grid": grid, "quantized": quantize_colors is not None,
            "color_budget": quantize_colors,
            "fidelity": color_fidelity(image, result)}


@mcp.tool
def quantize_sprite(source: str, colors: Annotated[int, Field(ge=2, le=256)],
                    output_path: str | None = None) -> dict:
    """Optionally quantize to an adaptive palette extracted from this image, without dithering."""
    from .images import quantize
    original = read_image(source)
    image = quantize(original, limit=colors)
    from .quality import color_fidelity
    return {"path": save(image, output_path, "quantized"), "color_budget": colors,
            "palette_colors": len(np.unique(np.asarray(image)[np.asarray(image)[..., 3] >= 128, :3], axis=0)),
            "palette_source": source, "dithering": False,
            "fidelity": color_fidelity(original, image)}


@mcp.tool
def experimental_artistic_finish(source: str, width: Size, height: Size,
        color_budget: Literal[6, 8, 12, 16, 24, 32] | None = None,
        outline_thickness: Annotated[int, Field(ge=0, le=8)] = 2,
        remove_isolated: bool = True, alpha_mask: str | None = None,
        profile: Literal["strict", "classic", "detailed"] = "classic",
        output_path: str | None = None) -> dict:
    """Apply Adaptive Color Ramps and spatial pixel clustering in OKLab at 64x64."""
    from .artistic_finish import finish_sprite
    image = read_image(source)
    if alpha_mask:
        mask = read_image(alpha_mask)
        alpha = mask.getchannel("A")
        if alpha.getextrema() == (255, 255):
            alpha = mask.convert("L")
        if alpha.size != image.size:
            raise ValueError("Alpha mask and source image must have identical dimensions.")
        image.putalpha(alpha)
    result, metrics = finish_sprite(image, width, height, color_budget, outline_thickness,
                                   remove_isolated, profile=profile, return_metrics=True)
    return {"path": save(result, output_path, "adaptive-color-ramps"),
            "width": width, "height": height, "color_budget": metrics["palette_colors"],
            "outline_thickness": outline_thickness, "remove_isolated": remove_isolated,
            "profile": profile, "finish": "adaptive-color-ramps+spatial-pixel-clustering",
            "color_space": "OKLab", "metrics": metrics}


@mcp.tool
def validate_sprite(source: str, width: Size | None = None, height: Size | None = None, palette: Palette | None = None) -> dict:
    """Measure dimensions, transparency, palette, margins and isolated pixels; visual review remains necessary."""
    from .collection import validate
    colors = palette_colors(palette)
    hex_colors = ['%02x%02x%02x' % tuple(c) for c in colors] if colors is not None else None
    return validate(read_image(source), width, height, hex_colors)


@mcp.tool
def compare_sprite_variations(sources: list[str], references: list[str] | None = None, scale: Annotated[int, Field(ge=1, le=16)] = 4,
        output_path: str | None = None) -> dict:
    """Create a nearest-neighbor comparison sheet with objective measurements."""
    from PIL import Image, ImageDraw
    from .collection import validate
    names = (references or []) + sources
    if not sources or len(names) > 24:
        raise ValueError('Supply 1–24 total images, including at least one candidate.')
    images = [read_image(name) for name in names]
    tile_w = min(2048, max(128, max(i.width for i in images) * scale + 16))
    tile_h = min(2048, max(128, max(i.height for i in images) * scale + 34))
    sheet = Image.new('RGBA', (tile_w * min(4, len(names)), tile_h * ((len(names)+3)//4)), '#777777')
    draw = ImageDraw.Draw(sheet)
    for index, (name, image) in enumerate(zip(names, images)):
        factor = max(1, min(scale, (tile_w-16)//image.width, (tile_h-34)//image.height))
        preview = image.resize((image.width*factor, image.height*factor), Image.Resampling.NEAREST)
        x, y = index % 4 * tile_w, index // 4 * tile_h
        sheet.alpha_composite(preview, (x+8, y+22))
        draw.text((x+4, y+4), ('ref ' if index < len(references or []) else '') + name.split('/')[-1][:24], fill='white')
    return {'path': save(sheet, output_path, 'comparison'), 'sources': names, 'measurements': [validate(image) for image in images]}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8766, path="/mcp", json_response=True, stateless_http=True)
