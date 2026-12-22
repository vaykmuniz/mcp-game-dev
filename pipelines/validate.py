"""Generate a reproducible contact sheet through the real MCP and inspect output invariants."""
import argparse
import asyncio
from base64 import b64decode
from io import BytesIO
import os
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from pipelines.check import session_at
from pixel_art_xl.images import ASSETS, asset_name, asset_path, finish, read_image, save
from pixel_art_xl.profiles import load_profile

SUBJECTS = {
    "guerreiro": "full-body medieval warrior in vivid orange plate armor, closed helmet, standing in ready pose, boots visible",
    "mago": "full-body mysterious mage wearing a deep purple hooded robe, holding a wooden staff with a lilac crystal, boots visible",
    "criatura": "small shadow monster, hunched charcoal creature, long clawed arms, pale glowing eyes and violet highlights",
    "espada": "one medieval steel longsword with copper crossguard and leather grip, diagonal, isolated icon, whole weapon visible",
    "arvore": "one oak tree with a gnarled trunk and olive green canopy, isolated RPG environment sprite with no ground",
    "construcao": "one medieval half-timbered inn, terracotta roof, oak beams and stone base, isolated RPG building sprite",
}


async def call(session, tool, arguments=None):
    result = await session.call_tool(tool, arguments or {})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    if result.structuredContent is not None:
        return result.structuredContent
    return result.content


def invariants(image, side, colors=None):
    data = np.asarray(image)
    alpha = data[..., 3]
    assert image.size == (side, side), image.size
    assert set(np.unique(alpha)) <= {0, 255}, "Fractional alpha"
    assert (alpha == 255).any(), "Empty sprite"
    used = set(map(tuple, data[alpha == 255, :3]))
    if colors is not None:
        allowed = set(map(tuple, colors))
        assert used <= allowed, "RGB outside palette"
    return {
        "transparent_percent": round(100 * float((alpha == 0).mean()), 2),
        "colors": len(used),
        "rgb_in_palette": used <= set(map(tuple, colors)) if colors is not None else None,
        "binary_alpha": True,
    }


def checker(size):
    canvas = Image.new("RGBA", size, "#e2e0dc")
    draw = ImageDraw.Draw(canvas)
    for y in range(0, size[1], 8):
        for x in range(0, size[0], 8):
            if (x // 8 + y // 8) % 2:
                draw.rectangle((x, y, x + 7, y + 7), fill="#c8c5c1")
    return canvas


def contact_sheet(directory, records):
    tile_width, row_height = 400, 168
    canvas = Image.new("RGB", (tile_width * 4, 44 + row_height * len(records)), "#242532")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=14)
    draw.text((12, 12), "Pixel Art XL  |  SDXL original · 32 x 32 · 64 x 64", fill="white", font=font)
    for row, (category, variants) in enumerate(records.items()):
        for column, variant in enumerate(variants):
            x, y = column * tile_width + 10, 42 + row * row_height
            draw.text((x, y), f"{category}  #{column + 1}  ·  seed {variant['seed']}", fill="#e4e1ec", font=font)
            for index, path in enumerate((variant["original_path"], variant["path_32"], variant["path"])):
                image = read_image(path)
                thumb = ImageOps.contain(image, (128, 128), Image.Resampling.NEAREST if index else Image.Resampling.LANCZOS)
                backing = checker((128, 128))
                backing.alpha_composite(thumb, ((128 - thumb.width) // 2, (128 - thumb.height) // 2))
                canvas.paste(backing.convert("RGB"), (x + index * 129, y + 22))
    canvas.save(directory / "comparison.png")


def pixie_comparison(directory):
    existing = sorted((ASSETS / "generated").glob("pixie-*.png"))
    existing = [path for path in existing if ".edited." not in path.name]
    if not existing:
        return []
    canvas = Image.new("RGB", (max(512, len(existing) * 136), 184), "#242532")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=14)
    draw.text((12, 9), "Pixie  |  outputs anteriores, prompts sem registro", fill="white", font=font)
    for index, path in enumerate(existing):
        image = read_image(str(path))
        backing = checker((128, 128))
        backing.alpha_composite(image.resize((128, 128), Image.Resampling.NEAREST))
        canvas.paste(backing.convert("RGB"), (index * 136 + 4, 34))
        draw.text((index * 136 + 4, 165), f"{image.width}px  {path.stem.split('-')[-1][:8]}", fill="white", font=font)
    canvas.save(directory / "pixie.png")
    return [path.relative_to(ASSETS).as_posix() for path in existing]


def write_manifest(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(temporary, path)


def next_variant_path(out, category, index):
    stem = f"{out}/{category}-{index}"
    candidate = stem
    attempt = 0
    endings = ("-sprite.png", "-sprite.original.png", "-32.png")
    while any(asset_path(candidate + ending).exists() for ending in endings):
        attempt += 1
        candidate = f"{stem}-retry{attempt}"
    return candidate


async def run(out, sampler, categories, only_smoke):
    profile = load_profile("medieval")
    directory = asset_path(out)
    directory.mkdir(parents=True, exist_ok=True)
    manifest = directory / "measurements.json"
    if manifest.exists():
        records = json.loads(manifest.read_text())["categories"]
    else:
        records = {}

    async with session_at(8766) as (session, _):
        print(json.dumps(await call(session, "get_model_info"), ensure_ascii=False), flush=True)
        for category in categories:
            variants = records.setdefault(category, [])
            for index in range(len(variants), 1 if only_smoke else 4):
                base = next_variant_path(out, category, index + 1)
                result = await call(session, "generate_sprite", {
                    "prompt": SUBJECTS[category], "profile": "medieval", "sampler": sampler,
                    "output_path": base + "-sprite.png", "seed": profile.seeds[index],
                })
                result["raw_path"] = result["path"]
                processed_64 = await call(session, "pixel_perfect_downscale", {
                    "source": result["original_path"], "width": 64, "height": 64,
                    "method": "nearest", "remove_flat_background": True, "asset_type": "sprite",
                    "output_path": base + "-sprite.png",
                })
                processed_32 = await call(session, "pixel_perfect_downscale", {
                    "source": result["original_path"], "width": 32, "height": 32,
                    "method": "nearest", "remove_flat_background": True, "asset_type": "sprite",
                    "output_path": base + "-32.png",
                })
                result["path"] = processed_64["path"]
                result["path_32"] = processed_32["path"]
                result["grid_32"] = None
                result["checks_32"] = invariants(read_image(result["path_32"]), 32)
                result["checks_64"] = invariants(read_image(result["path"]), 64)
                variants.append(result)
                write_manifest(manifest, {"categories": records})
                print(f"{category} {index + 1}: {result['seconds']} s | "
                      f"pico de VRAM {result['peak_vram_bytes']}", flush=True)
                contact_sheet(directory, records)
        if records and any(records.values()):
            first = next(variants[0] for variants in records.values() if variants)
            blocks = await call(session, "view_sprite", {"source": first["path"], "scale": 2})
            visual = next(block for block in blocks if block.type == "image")
            assert Image.open(BytesIO(b64decode(visual.data))).size == (128, 128)
        write_manifest(manifest, {
            "categories": records, "pixie_sources": pixie_comparison(directory),
            "model_info": await call(session, "get_model_info"),
        })
        print(f"Folha de comparação em {directory / 'comparison.png'}", flush=True)


def refine(out):
    """Reprocess retained originals after adjusting the pixel finishing pipeline."""
    root = asset_path(out)
    data = json.loads((root / "measurements.json").read_text())
    directory = root / "refined"
    directory.mkdir(exist_ok=False)
    for category, variants in data["categories"].items():
        for index, variant in enumerate(variants, 1):
            original = read_image(variant["original_path"])
            for side in (32, 64):
                finished, grid = finish(original, side, side)
                name = directory / f"{category}-{index}-{side}-sprite.png"
                path = save(finished, asset_name(name), "sprite")
                if side == 32:
                    variant.update(path_32=path, grid_32=grid, checks_32=invariants(finished, side))
                else:
                    variant.update(path=path, grid=grid, checks_64=invariants(finished, side))
    contact_sheet(directory, data["categories"])
    write_manifest(directory / "measurements.json", data)
    print(f"Folha refinada em {directory / 'comparison.png'}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="outputs/validation")
    parser.add_argument("--sampler", choices=("euler", "lcm"), default="lcm")
    parser.add_argument("--category", action="append", choices=SUBJECTS)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--refine", action="store_true", help="Reprocess cached originals without rerunning SDXL")
    args = parser.parse_args()
    if args.refine:
        refine(args.out)
    else:
        asyncio.run(run(args.out, args.sampler, args.category or list(SUBJECTS), args.smoke))


if __name__ == "__main__":
    main()
