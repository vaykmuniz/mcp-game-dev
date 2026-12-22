"""Compare Pixel Art XL post-processing on archived originals without inference."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pixel_art_xl.collection import downscale  # noqa: E402
from pixel_art_xl.images import clean_isolated_color_pixels, quantize, remove_background  # noqa: E402
from pixel_art_xl.profiles import background_removal_enabled  # noqa: E402
from pixel_art_xl.quality import color_fidelity  # noqa: E402

BUDGETS = (12, 16, 24, 32)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def color_distribution(image):
    array = np.asarray(image.convert("RGBA"))
    mask = array[..., 3] >= 128
    colors, counts = np.unique(array[mask, :3], axis=0, return_counts=True) if mask.any() else ([], [])
    ordered = np.argsort(counts)[::-1][:16]
    return {
        "colors": int(len(colors)),
        "opaque_pixels": int(mask.sum()),
        "transparent_pixels": int((~mask).sum()),
        "dominant_share": round(float(counts.max() / mask.sum()), 6) if mask.any() else 0.0,
        "dominant_colors": [
            {"hex": "#%02X%02X%02X" % tuple(map(int, colors[i])), "pixels": int(counts[i])}
            for i in ordered
        ],
    }


def write_gallery(entries, path, scale=4, columns=4):
    tile = 256
    label_height = 24
    margin = 8
    rows = (len(entries) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * (tile + margin) + margin,
                                rows * (tile + label_height + margin) + margin), "#34363b")
    draw = ImageDraw.Draw(canvas)
    for index, (label, image) in enumerate(entries):
        column, row = index % columns, index // columns
        x = margin + column * (tile + margin)
        y = margin + row * (tile + label_height + margin)
        draw.text((x + 4, y + 5), label, fill="white")
        image = image.convert("RGBA")
        factor = max(1, min(scale, tile // image.width, tile // image.height))
        zoom = image.resize((image.width * factor, image.height * factor), Image.Resampling.NEAREST)
        checker = Image.new("RGBA", zoom.size, "#777777")
        checker.alpha_composite(zoom)
        canvas.paste(checker.convert("RGB"), (x + (tile - zoom.width) // 2,
                                                y + label_height + (tile - zoom.height) // 2))
    canvas.save(path)


def run(source_path, out, width, height, asset_type, pixeloe_thickness):
    with Image.open(source_path) as source_file:
        original = source_file.convert("RGBA")
    remove_bg = background_removal_enabled(asset_type)
    prepared = remove_background(original) if remove_bg else original.copy()
    stages = {"00_raw_original": original, "01_background_policy": prepared}

    nearest, _ = downscale(prepared, width, height, "nearest")
    pixeloe, _ = downscale(prepared, width, height, "pixeloe", pixeloe_thickness=pixeloe_thickness)
    grid, _ = downscale(prepared, width, height, "grid")
    stages["02_nearest_no_quantization"] = nearest
    stages["03_pixeloe_no_quantization"] = pixeloe
    stages["04_current_pipeline_baseline"] = grid

    variants = {
        "nearest_no_quantization": nearest,
        "pixeloe_no_quantization": pixeloe,
        "current_pipeline_baseline": grid,
    }
    for budget in BUDGETS:
        variant = quantize(pixeloe, limit=budget)
        variants[f"pixeloe_adaptive_{budget}_colors"] = variant
    variants["pixeloe_adaptive_cleanup"] = clean_isolated_color_pixels(pixeloe)

    case_out = out / source_path.stem
    if case_out.exists():
        raise FileExistsError(f"Refusing to overwrite {case_out}")
    case_out.mkdir(parents=True)
    for name, image in stages.items():
        image.save(case_out / f"{name}.png")
    metrics = {}
    gallery = [("Original · native", original)]
    for name, image in variants.items():
        image.save(case_out / f"{name}.png")
        item = color_fidelity(original, image)
        metrics[name] = {**color_distribution(image), "fidelity": item}
        gallery.append((name.replace("_", " "), image))
    gallery.insert(1, ("Background policy", prepared))
    write_gallery(gallery, case_out / "comparison-nearest-4x.png")
    record = {
        "source": str(source_path), "source_sha256": digest(source_path),
        "asset_type": asset_type, "background_removed": remove_bg,
        "dimensions": {"original": list(original.size), "target": [width, height]},
        "parameters": {"quantization_budgets": list(BUDGETS), "palette": "adaptive from each image",
                       "dithering": False, "pixeloe_thickness": pixeloe_thickness},
        "stages": {name: color_distribution(image) for name, image in stages.items()},
        "variants": metrics,
        "gallery": str((case_out / "comparison-nearest-4x.png").relative_to(ROOT)),
        "limitations": ["PixelOE may generate colors absent from the source; its alpha is nearest-sampled.",
                        "Color-fidelity metrics complement but do not replace visual inspection.",
                        "The current pipeline baseline is the existing background policy plus grid normalization, with no quantization."],
    }
    (case_out / "report.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path, help="Archived .original.png/.original.webp files; no inference is run")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/diagnostics/postprocessing-benchmark")
    parser.add_argument("--width", type=int, default=256)
    parser.add_argument("--height", type=int, default=256)
    parser.add_argument("--asset-type", choices=("sprite", "tile", "texture", "scene", "ui"), default="sprite")
    parser.add_argument("--pixeloe-thickness", type=int, default=3)
    args = parser.parse_args()
    sources = [path.resolve() for path in args.sources]
    missing = [str(path) for path in sources if not path.is_file()]
    if missing:
        parser.error(f"missing source file(s): {', '.join(missing)}")
    if args.out.exists():
        parser.error(f"refusing to overwrite benchmark output: {args.out}")
    args.out.mkdir(parents=True)
    reports = [run(path, args.out, args.width, args.height, args.asset_type, args.pixeloe_thickness)
               for path in sources]
    (args.out / "manifest.json").write_text(json.dumps({"cases": reports}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.out), "cases": len(reports),
                      "galleries": [case["gallery"] for case in reports]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
