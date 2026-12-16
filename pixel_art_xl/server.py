"""Local Streamable HTTP MCP entry point."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastmcp import FastMCP
from fastmcp.utilities.types import Image as MCPImage
from pydantic import Field

from .engine import Engine
from .images import BACKGROUND_TOLERANCE, normalize, palette_colors, png_bytes, quantize, read_image, remove_background as clear_background, save
from .weights import ROOT

load_dotenv(ROOT / ".env")
mcp = FastMCP("pixel-art-xl")
engine = Engine()
worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sdxl")
Size = Annotated[int, Field(ge=1, le=256)]
Sampler = Literal["euler", "lcm"]
Seed = Annotated[int, Field(ge=0, lt=2**53)]
Steps = Annotated[int, Field(ge=1, le=60)]
Guidance = Annotated[float, Field(ge=1, le=15)]
Lora = Annotated[float, Field(ge=0, le=2)]
Strength = Annotated[float, Field(gt=0, le=1)]
Palette = str | list[str]


async def _render(options):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(worker, partial(engine.render, **options))


@mcp.tool
async def generate_sprite(
    prompt: str, negative_prompt: str | None = None, width: Size | None = None, height: Size | None = None,
    palette: Palette | None = None, reference_image: str | None = None, seed: Seed | None = None,
    steps: Steps | None = None, guidance_scale: Guidance | None = None, lora_strength: Lora | None = None,
    output_path: str | None = None, profile: str | None = None, sampler: Sampler = "euler",
    transparent: bool = True,
) -> dict:
    """Generate a sprite and save the raw image plus normalized PNG. References are relative to game-assets and the outputs/ prefix selects the workspace output directory."""
    options = locals().copy()
    return (await _render(options))[0]


@mcp.tool
async def generate_variations(
    prompt: str, count: Annotated[int, Field(ge=2, le=8)] = 4, negative_prompt: str | None = None,
    width: Size | None = None, height: Size | None = None, palette: Palette | None = None,
    reference_image: str | None = None, seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "lcm", transparent: bool = True,
) -> dict:
    """Generate independent alternatives. A seed starts a sequence, and filenames receive numbered suffixes."""
    options = locals().copy()
    return {"variations": await _render(options)}


@mcp.tool
async def edit_sprite(
    source: str, prompt: str, strength: Strength = 0.4, negative_prompt: str | None = None,
    width: Size | None = None, height: Size | None = None, palette: Palette | None = None,
    seed: Seed | None = None, steps: Steps | None = None, guidance_scale: Guidance | None = None,
    lora_strength: Lora | None = None, output_path: str | None = None, profile: str | None = None,
    sampler: Sampler = "euler", transparent: bool = True,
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
    palette: Palette | None = None, seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler", transparent: bool = True,
) -> dict:
    """Inpaint a region. Use a same-size mask with white selected or nontransparent selected. Outside RGBA is exact."""
    options = locals().copy()
    return (await _render(options))[0]


@mcp.tool
async def generate_from_reference(
    prompt: str, reference_image: str | None = None, reference_strength: Strength | None = None,
    negative_prompt: str | None = None, width: Size | None = None, height: Size | None = None,
    palette: Palette | None = None, seed: Seed | None = None, steps: Steps | None = None,
    guidance_scale: Guidance | None = None, lora_strength: Lora | None = None, output_path: str | None = None,
    profile: str | None = None, sampler: Sampler = "euler", transparent: bool = True,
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
def apply_palette(
    source: str, palette: Palette, output_path: str | None = None,
) -> dict:
    """Map opaque pixels to exact RGB entries. Accepts RGB hex values or GPL/HEX files in game-assets."""
    colors = palette_colors(palette)
    image = quantize(read_image(source), colors)
    return {"path": save(image, output_path, "palette"), "palette_colors": len(colors)}


@mcp.tool
def remove_background(
    source: str, output_path: str | None = None, tolerance: Annotated[int, Field(ge=0, le=100)] = BACKGROUND_TOLERANCE,
    background_color: str | None = None,
) -> dict:
    """Remove a flat frame-connected background. Optionally specify a hex background color."""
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
    return await asyncio.to_thread(engine.info)


@mcp.tool
def analyze_sprite_collection(refresh: bool = False) -> dict:
    """Inventory the curated Neuronio collection, separating sprite candidates and documents."""
    from .collection import inventory, identity
    if refresh:
        inventory.cache_clear()
    return {"identity": identity(), "inventory": inventory()}


@mcp.tool
def extract_sprite_palette(sources: list[str], max_colors: Annotated[int, Field(ge=1, le=256)] = 16) -> dict:
    """Extract the most frequent opaque colors from selected PNG references."""
    from .collection import extract_palette
    return {"palette": extract_palette(sources, max_colors), "sources": sources}


@mcp.tool
def find_sprite_references(category: str | None = None, query: str = "", limit: Annotated[int, Field(ge=1, le=16)] = 4) -> dict:
    """Find curated sprite PNGs by category: character, creature, building, boss, icon or environment."""
    from .collection import references
    return {"references": references(category, query, limit), "category": category, "query": query}


async def _style_generate(prompt, category, references, source, mode, count, seed, width, height, strength, reference_strength, sampler, output_path):
    from .collection import references as find_references, extract_palette, identity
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
    palette = extract_palette(chosen, 16)
    art = identity()
    category_style = art['observations'].get(category or '', '')
    styled_prompt = f"{prompt.strip()}, {category_style}" if category_style else prompt.strip()
    options = dict(prompt=styled_prompt, profile='neuronio',
                   width=width, height=height, seed=seed, count=count, sampler=sampler,
                   output_path=output_path, palette=palette,
                   source=source if mode == 'img2img' else None, strength=strength,
                   reference_images=chosen if mode == 'ip_adapter' else [], reference_strength=reference_strength)
    result = await _render(options)
    for item in result:
        item.update(style_references=chosen, palette=palette, category=category, reference_mode=mode)
    return {"variations": result}


@mcp.tool
async def generate_style_consistent_sprite(prompt: str, category: str = "character", references: list[str] | None = None,
        mode: Literal["ip_adapter", "img2img"] = "ip_adapter", source: str | None = None, seed: Seed | None = None,
        width: Size = 32, height: Size = 48, strength: Strength = 0.4, reference_strength: Strength = 0.5,
        sampler: Sampler = "lcm", output_path: str | None = None) -> dict:
    """Generate a sprite using curated references, category styling and a reference-derived palette."""
    return (await _style_generate(prompt, category, references, source, mode, 1, seed, width, height, strength, reference_strength, sampler, output_path))['variations'][0]


@mcp.tool
async def generate_sprite_from_reference(prompt: str, references: list[str], mode: Literal["ip_adapter", "img2img"] = "ip_adapter",
        source: str | None = None, category: str = "character", seed: Seed | None = None, width: Size = 32,
        height: Size = 48, strength: Strength = 0.4, reference_strength: Strength = 0.5,
        sampler: Sampler = "lcm", output_path: str | None = None) -> dict:
    """Generate from selected visual references; img2img also requires source."""
    if not references:
        raise ValueError("Supply at least one reference.")
    return (await _style_generate(prompt, category, references, source, mode, 1, seed, width, height, strength, reference_strength, sampler, output_path))['variations'][0]


@mcp.tool
async def generate_sprite_variations(source: str, prompt: str, count: Annotated[int, Field(ge=2, le=8)] = 4,
        references: list[str] | None = None, category: str = "character", seed: Seed | None = None,
        width: Size = 32, height: Size = 48, strength: Strength = 0.4, sampler: Sampler = "lcm",
        output_path: str | None = None) -> dict:
    """Generate reproducible img2img variations of an existing character."""
    return await _style_generate(prompt, category, references or [source], source, 'img2img', count, seed, width, height, strength, 0.5, sampler, output_path)


@mcp.tool
def pixel_perfect_downscale(source: str, width: Size, height: Size, method: Literal["nearest", "dominant", "grid", "pixeloe"] = "grid",
        palette: Palette | None = None, color_limit: Annotated[int, Field(ge=1, le=256)] = 20,
        cleanup_isolated: bool = False, remove_flat_background: bool = False, output_path: str | None = None) -> dict:
    """Reduce a PNG with solid pixels; isolated-pixel cleanup and background removal are optional."""
    from .collection import downscale
    image = read_image(source)
    if remove_flat_background:
        image = clear_background(image)
    result, grid = downscale(image, width, height, method, cleanup_isolated, palette, color_limit)
    return {"path": save(result, output_path, 'downscaled'), "width": width, "height": height, "method": method, "grid": grid}


@mcp.tool
def apply_sprite_palette(source: str, palette: Palette, output_path: str | None = None) -> dict:
    """Apply an exact RGB palette without dithering."""
    colors = palette_colors(palette)
    image = quantize(read_image(source), colors)
    return {"path": save(image, output_path, "palette"), "palette_colors": len(colors)}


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
