"""Run the paired sprite benchmark through the local Pixel Art XL MCP."""
import argparse
import asyncio
from hashlib import sha256
from html import escape
from importlib.metadata import version
import json
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw

from pipelines.check import session_at
from pipelines.validate import call
from pixel_art_xl.collection import extract_palette
from pixel_art_xl.images import asset_path, read_image, save
from pixel_art_xl.weights import REVISION

SIZES = (32, 64, 96, 128)
PIPELINES = {
    "A": ("lora", "nearest", "SDXL + Pixel Art XL + Nearest Neighbor"),
    "B": ("lora", "pixeloe", "SDXL + Pixel Art XL + PixelOE"),
    "C": ("base", "pixeloe", "SDXL + PixelOE"),
    "D": ("reference", "pixeloe", "SDXL img2img + Pixel Art XL + PixelOE"),
}
SUBJECTS = {
    "character": (
        "neuronio-game/minions/coragem.png",
        "compact orange and yellow courage warrior with red accents, stylized large head and short limbs",
    ),
    "creature": (
        "neuronio-game/enemy/ansiedade.png",
        "compact hunched charcoal and dark violet anxiety creature, pale accents and a distinct head and limbs",
    ),
}
STYLE = (
    "full-body three-quarter view at ground level, centered with a clear white margin on every side, "
    "selective dark outlines, block shading, contiguous color clusters, no ground shadow"
)
GENERATION = {
    "profile": "neuronio", "width": 128, "height": 128, "steps": 40,
    "guidance_scale": 5.5, "sampler": "euler", "transparent": True,
}
BACKGROUND = "#ffffff"
MASK_REVISION = "white-with-border-fallback"


def write_text(path, value):
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(value, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def update_manifest(path, manifest):
    write_text(path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")


def image_path(path, image):
    if not asset_path(path).is_file():
        save(image, path, "benchmark")
    return path


def enlarge(image):
    return image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST)


async def generate(session, out, theme, subject, seed, condition):
    options = {**GENERATION, "seed": seed, "prompt": subject["prompt"],
               "lora_strength": 0 if condition == "base" else 1.1}
    tool = "generate_sprite"
    if condition == "reference":
        tool = "edit_sprite"
        original = read_image(subject["reference"])
        side = max(original.size) + 8
        canvas = Image.new("RGBA", (side, side))
        canvas.paste(original, ((side - original.width) // 2, (side - original.height) // 2))
        options.update(strength=0.4, source=image_path(f"{out}/{theme}/img2img-source.png", canvas))
    # Each attempt owns its own path. An interrupted request may still finish on the server.
    options["output_path"] = f"{out}/{theme}/{seed}/{condition}-{uuid4().hex[:8]}.png"
    return await call(session, tool, options)


async def background_mask(session, source):
    stem = source.removesuffix(".original.png")
    white = stem + "-alpha.png"
    if not asset_path(white).is_file():
        await call(session, "remove_background", {
            "source": source, "background_color": BACKGROUND, "output_path": white,
        })
    white_image = read_image(white)
    pixels = white_image.width * white_image.height
    white_area = white_image.getchannel("A").histogram()[0]
    if 0.1 <= white_area / pixels <= 0.95:
        return white, BACKGROUND
    automatic = stem + "-border-alpha.png"
    if not asset_path(automatic).is_file():
        await call(session, "remove_background", {"source": source, "output_path": automatic})
    automatic_area = read_image(automatic).getchannel("A").histogram()[0]
    if white_area > pixels * 0.95 or white_area < automatic_area <= pixels * 0.95:
        return automatic, "auto"
    return white, BACKGROUND


async def reduce(session, out, key, source, masked, background, side, method, palette):
    path = f"{out}/{key}-foreground.png"
    if not asset_path(path).is_file():
        await call(session, "pixel_perfect_downscale", {
            "source": masked, "width": side, "height": side,
            "method": method, "palette": palette, "output_path": path,
        })
    validation = await call(session, "validate_sprite", {
        "source": path, "width": side, "height": side, "palette": palette,
    })
    validation["checks"]["transparency"] = 0 in validation["metrics"]["alpha_values"]
    zoom = image_path(f"{out}/{key}-foreground-4x.png", enlarge(read_image(path)))
    zoom_image = read_image(zoom)
    expected = enlarge(read_image(path))
    validation["checks"]["nearest_4x"] = zoom_image.size == expected.size and zoom_image.tobytes() == expected.tobytes()
    return {"path": path, "zoom": zoom, "source": source, "background": background,
            "mask_revision": MASK_REVISION, "validation": validation}


def checkerboard(image):
    board = Image.new("RGBA", image.size, "#dddddd")
    draw = ImageDraw.Draw(board)
    for y in range(0, image.height, 8):
        for x in range(0, image.width, 8):
            if (x // 8 + y // 8) % 2:
                draw.rectangle((x, y, x + 7, y + 7), fill="#b0b0b0")
    board.alpha_composite(image)
    return board


def png_sheet(directory, theme, side, subject, seeds, entries):
    slot = max(side * 4, *read_image(subject["zoom"]).size) + 16
    native_height = max(side, read_image(subject["path"]).height)
    height = slot + native_height + 55
    sheet = Image.new("RGBA", (slot * 5, height * len(seeds) + 30), "#f4f4f4")
    draw = ImageDraw.Draw(sheet)
    for column, label in enumerate(("Original", *PIPELINES)):
        draw.text((column * slot + 8, 8), label, fill="black")
    for row, seed in enumerate(seeds):
        top = row * height + 30
        draw.text((8, top), str(seed), fill="black")
        for column, entry in enumerate((subject, *(entries.get(f"{theme}/{seed}/{p}-{side}") for p in PIPELINES))):
            if entry is None:
                draw.text((column * slot + 8, top + 20), "Pendente", fill="black")
                continue
            for key, y in (("path", top + 20), ("zoom", top + native_height + 33)):
                image = checkerboard(read_image(entry[key]))
                sheet.alpha_composite(image, (column * slot + (slot - image.width) // 2, y))
    path = directory / f"{theme}-{side}.png"
    temporary = path.with_suffix(".tmp")
    sheet.save(temporary, format="PNG")
    temporary.replace(path)
    return path.name


def review(directory, out, manifest):
    def relative(name):
        return escape(name.removeprefix(f"{out}/"), quote=True)

    def cell(entry):
        if entry is None:
            return "<td>Pendente</td>"
        checks = entry.get("validation", {}).get("checks", {})
        failed = ", ".join(name for name, passed in checks.items() if passed is False)
        margins = entry.get("validation", {}).get("metrics", {}).get("margins") or []
        status = f"<small>Verificar {escape(failed)}</small>" if failed else ""
        if 0 in margins:
            status += "<small>Silhueta toca a borda</small>"
        source = f'<a href="{relative(entry["source"])}">Original SDXL</a>' if entry.get("source") else ""
        return (
            f'<td><img loading="lazy" alt="1×" src="{relative(entry["path"])}">'
            f'<img loading="lazy" alt="4×" src="{relative(entry["zoom"])}">{source}{status}</td>'
        )

    sections = []
    entries = manifest["results"]
    for theme, subject in manifest["config"]["subjects"].items():
        seeds = [seed for seed in manifest["config"]["seeds"] if any(
            f"{theme}/{seed}/{pipeline}-{side}" in entries for pipeline in PIPELINES for side in SIZES
        )]
        if not seeds:
            continue
        for side in SIZES:
            rows = []
            for seed in seeds:
                cells = [cell(subject)]
                for pipeline, (condition, _, _) in PIPELINES.items():
                    entry = entries.get(f"{theme}/{seed}/{pipeline}-{side}")
                    if entry is not None:
                        original = manifest["generations"][f"{theme}/{seed}/{condition}"]["original_path"]
                        entry = {**entry, "source": original}
                    cells.append(cell(entry))
                rows.append(f'<tr><th scope="row">{seed}</th>{"".join(cells)}</tr>')
            png = png_sheet(directory, theme, side, subject, seeds, entries)
            headers = "".join(f"<th>{label}</th>" for label in ("Seed", "Original", *PIPELINES))
            sections.append(
                f'<h2>{theme} · {side}×{side}</h2><p><a href="{png}">Folha PNG</a></p>'
                f'<div class="scroll"><table><thead><tr>{headers}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table></div>'
            )
    legend = "".join(f"<li>{key} · {label}</li>" for key, (_, _, label) in PIPELINES.items())
    write_text(directory / "comparison.html", f"""<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><title>Comparação de sprites</title>
<style>
body {{font: 16px system-ui; margin: 2rem; color: #20232a}}
.scroll {{overflow-x: auto}} table {{border-collapse: collapse}}
th, td {{padding: 12px; border: 1px solid #ddd; text-align: center}}
img {{display: block; margin: 10px auto; image-rendering: pixelated;
background: repeating-conic-gradient(#ccc 0% 25%, #eee 0% 50%) 0 0 / 16px 16px}}
small {{display: block; color: #943221}}
</style>
<h1>Comparação de sprites</h1>
<p>Cada célula mostra o sprite a 1× e depois a 4×. {len(entries)} de 160 resultados.</p>
<ul>{legend}</ul>
<p><a href="manifest.json">Manifesto e validações</a></p>
{"".join(sections)}
</html>
""")


async def run(args, directory):
    out = args.out
    path = directory / "manifest.json"
    subjects = {}
    for theme, (default, prompt) in SUBJECTS.items():
        reference = getattr(args, theme) or default
        original = read_image(reference)
        subjects[theme] = {
            "reference": reference, "sha256": sha256(asset_path(reference).read_bytes()).hexdigest(),
            "prompt": f"{prompt}, {STYLE}", "palette": extract_palette([reference], 16),
            "path": f"{out}/{theme}/original.png", "zoom": f"{out}/{theme}/original-4x.png",
        }
    config = {
        "subjects": subjects, "seeds": list(range(19437, 19442)), "sizes": list(SIZES),
        "native_resolution": 1024, "generation": GENERATION, "model_revisions": REVISION,
        "pipelines": {key: list(value) for key, value in PIPELINES.items()},
        "pixeloe": {"version": version("pixeloe"), "backend": "torch/cpu", "mode": "contrast",
                    "thickness": 3, "pixel_size": 8},
    }
    manifest = json.loads(path.read_text()) if path.exists() else {
        "config": config, "generations": {}, "results": {},
    }
    if manifest["config"] != config:
        raise ValueError("Existing manifest has a different comparison configuration.")
    for subject in subjects.values():
        original = read_image(subject["reference"])
        image_path(subject["path"], original)
        image_path(subject["zoom"], enlarge(original))
    update_manifest(path, manifest)
    try:
        async with session_at(8766) as (session, _):
            hardware = await call(session, "get_model_info")
            if hardware["native_resolution"] != config["native_resolution"]:
                raise RuntimeError("Restart the MCP with PIXEL_ART_XL_NATIVE_RESOLUTION=1024.")
            manifest["hardware"] = hardware
            update_manifest(path, manifest)
            seeds = config["seeds"][:1] if args.pilot else config["seeds"]
            for seed in seeds:
                for theme, subject in subjects.items():
                    for pipeline, (condition, method, _) in PIPELINES.items():
                        raw_key = f"{theme}/{seed}/{condition}"
                        if raw_key not in manifest["generations"]:
                            print(f"SDXL {raw_key}", flush=True)
                            manifest["generations"][raw_key] = await generate(session, out, theme, subject, seed, condition)
                            update_manifest(path, manifest)
                        source = manifest["generations"][raw_key]["original_path"]
                        pending = {
                            side: f"{theme}/{seed}/{pipeline}-{side}" for side in SIZES
                            if manifest["results"].get(f"{theme}/{seed}/{pipeline}-{side}", {}).get(
                                "mask_revision"
                            ) != MASK_REVISION
                        }
                        if pending:
                            masked, background = await background_mask(session, source)
                            for side, key in pending.items():
                                manifest["results"][key] = await reduce(
                                    session, out, key, source, masked, background, side, method, subject["palette"],
                                )
                                update_manifest(path, manifest)
                        print(f"{theme}/{seed}/{pipeline}: {len(manifest['results'])}/160", flush=True)
                    review(directory, out, manifest)
    finally:
        review(directory, out, manifest)
        print(directory / "comparison.html", flush=True)


def main():
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="outputs/benchmark-pixeloe", help="Output directory under outputs/")
    parser.add_argument("--character", help="Character reference PNG relative to exemples/game-assets/")
    parser.add_argument("--creature", help="Creature reference PNG relative to exemples/game-assets/")
    parser.add_argument("--pilot", action="store_true", help="Run only the first seed per subject")
    args = parser.parse_args()
    if Path(args.out).parts[:1] != ("outputs",) or len(Path(args.out).parts) < 2:
        parser.error("--out must be a directory under outputs/")
    args.out = Path(args.out).as_posix()
    directory = asset_path(args.out)
    directory.mkdir(parents=True, exist_ok=True)
    # This lock guards one output directory. The running MCP owns the GPU lease.
    with (directory / ".benchmark.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error(f"Benchmark already running in {directory}")
        asyncio.run(run(args, directory))


if __name__ == "__main__":
    main()
