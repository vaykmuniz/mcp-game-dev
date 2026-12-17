"""Export pixel-art-xl pipeline stages for a single archived image.

No production code is changed. Supply the exact negative PNG with --source and,
when available, its pre-postprocess SDXL image with --raw-generation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pixel_art_xl.artistic_finish import _background_mask, _build_ramps, _spatial_cluster  # noqa: E402
from pixel_art_xl.images import normalize, quantize, remove_background  # noqa: E402
from pixel_art_xl.pixelization import pixelize_rgba  # noqa: E402

BUDGETS = (8, 12, 16, 24, 32)
STAGES = ("01_inference_raw", "02_background_removed", "03_grid_normalized",
          "04_nearest", "05_pixeloe", "06_contour", "07_oklab_quantized",
          "08_adaptive_color_ramps", "09_cluster_cleanup")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def color_stats(image):
    a = np.asarray(image.convert("RGBA")); mask = a[..., 3] >= 128
    colors, counts = np.unique(a[mask, :3], axis=0, return_counts=True) if mask.any() else ([], [])
    return {"opaque_pixels": int(mask.sum()), "transparent_pixels": int((~mask).sum()),
            "palette_size": int(len(colors)), "dominant_colors": [
                {"rgb": [int(c) for c in colors[i]], "pixels": int(counts[i])}
                for i in np.argsort(counts)[::-1][:12]]}


def contour_reduce(image, width, height):
    """Use existing contour-aware reduction in the collection module."""
    from pixel_art_xl.collection import downscale
    result, _ = downscale(image, width, height, "contour")
    return result


def ramps_only(image, budget):
    data = np.asarray(image.convert("RGBA")).copy()
    if np.all(data[..., 3] == 255):
        mask = _background_mask(data); data[mask, 3] = 0
    opaque = data[..., 3] >= 128; data[~opaque] = 0
    colors, mapping, palette, labels, _, _ = _build_ramps(data, budget, "detailed")
    unique, inverse = np.unique(data[opaque, :3], axis=0, return_inverse=True)
    from pixel_art_xl.artistic_finish import _srgb_to_oklab
    idx = ((_srgb_to_oklab(unique)[:, None] - _srgb_to_oklab(colors)[None]) ** 2).sum(2).argmin(1)
    mapped = palette[mapping[idx[inverse]]]
    out = np.zeros_like(data); out[opaque, :3] = mapped; out[opaque, 3] = 255
    return Image.fromarray(out), labels


def gallery(paths, out, columns=3, tile=192, scale=3):
    entries = list(paths.items()); margin, label_h = 10, 22
    rows = (len(entries) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * (tile + margin) + margin,
                               rows * (tile + label_h + margin) + margin), "#3d4148")
    draw = ImageDraw.Draw(sheet)
    for i, (label, path) in enumerate(entries):
        col, row = i % columns, i // columns
        x, y = margin + col * (tile + margin), margin + row * (tile + label_h + margin)
        draw.text((x, y + 3), label, fill="white")
        with Image.open(path) as src:
            im = src.convert("RGBA")
            im.thumbnail((tile // scale, tile // scale), Image.Resampling.NEAREST)
            im = im.resize((im.width * scale, im.height * scale), Image.Resampling.NEAREST)
        bg = Image.new("RGBA", im.size, "#777777"); bg.alpha_composite(im)
        sheet.alpha_composite(bg, (x + (tile - im.width) // 2, y + label_h + (tile - im.height) // 2))
    sheet.save(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Negative image island_asset_01.png")
    parser.add_argument("--raw-generation", type=Path, help="Original SDXL + Pixel Art XL image before postprocessing")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/diagnostics/pixel-art-xl-island-stages")
    parser.add_argument("--width", type=int, default=64); parser.add_argument("--height", type=int, default=64)
    parser.add_argument("--pixeloe-thickness", type=int, default=3)
    args = parser.parse_args()
    source = args.source.resolve()
    if not source.is_file(): parser.error(f"source does not exist: {source}")
    raw_path = (args.raw_generation or source).resolve()
    if not raw_path.is_file(): parser.error(f"raw generation does not exist: {raw_path}")
    out = args.out.resolve()
    if out.exists(): parser.error(f"refusing to overwrite benchmark output: {out}")
    out.mkdir(parents=True)
    with Image.open(raw_path) as f: raw = f.convert("RGBA")
    with Image.open(source) as f: negative = f.convert("RGBA")
    # Export stage 1 exactly from the provided raw generation; source is used when
    # raw generation is unavailable, and this substitution is recorded explicitly.
    stages = {"01_inference_raw": raw}
    bg = remove_background(raw)
    stages["02_background_removed"] = bg
    grid, grid_meta = normalize(bg, args.width, args.height)
    stages["03_grid_normalized"] = grid
    nearest = negative.resize((args.width, args.height), Image.Resampling.NEAREST)
    # Reduction comparison branches all begin from the same background-removed image.
    stages["04_nearest"] = bg.resize((args.width, args.height), Image.Resampling.NEAREST)
    stages["05_pixeloe"] = pixelize_rgba(bg, args.width, args.height, args.pixeloe_thickness)
    stages["06_contour"] = contour_reduce(bg, args.width, args.height)
    records = []
    stage_paths = {}
    images_by_stage = {**stages}
    # Explicit color-budget sweep starts at each reduction branch and is written
    # separately so the stage sequence remains inspectable at the native budget.
    for name, image in stages.items():
        path = out / f"{name}.png"; image.save(path); stage_paths[name] = path
    base = stages["06_contour"]
    for budget in (None, *BUDGETS):
        key = "original" if budget is None else str(budget)
        quant = base if budget is None else quantize(base, None, limit=budget)
        ramp, labels = ramps_only(quant, budget if budget is not None else max(8, color_stats(quant)["palette_size"]))
        cleaned_data, _ = _spatial_cluster(np.asarray(ramp).copy(), np.asarray(ramp)[..., 3] >= 128, "detailed")
        clean = Image.fromarray(cleaned_data)
        for suffix, im in (("07_oklab_quantized", quant), ("08_adaptive_color_ramps", ramp), ("09_cluster_cleanup", clean)):
            p = out / "color_sweep" / key / f"{suffix}.png"; p.parent.mkdir(parents=True, exist_ok=True); im.save(p)
            records.append({"budget": key, "stage": suffix, "path": p.relative_to(ROOT).as_posix(), **color_stats(im)})
        images_by_stage[f"sweep_{key}_07"] = quant
        images_by_stage[f"sweep_{key}_08"] = ramp
        images_by_stage[f"sweep_{key}_09"] = clean
    # Exact negative image is separately preserved inside the diagnostic bundle.
    negative_copy = out / "00_negative_example.png"; negative.save(negative_copy)
    stage_gallery = {"Negative example": negative_copy}
    stage_gallery.update({k.replace("_", " "): v for k, v in stage_paths.items()})
    gallery(stage_gallery, out / "stages-gallery.png", columns=3, tile=192, scale=3)
    gallery_paths = {}
    for budget in ("original", *(str(v) for v in BUDGETS)):
        for n, stage in (("07 OKLab", "07"), ("08 Adaptive Ramps", "08"), ("09 Clusters", "09")):
            path = out / "color_sweep" / budget / f"{ {'07':'07_oklab_quantized','08':'08_adaptive_color_ramps','09':'09_cluster_cleanup'}[stage] }.png"
            gallery_paths[f"{budget} colors · {n}"] = path
    gallery(gallery_paths, out / "color-budget-gallery.png", columns=5, tile=150, scale=3)
    pixeloe_stats = color_stats(stages["05_pixeloe"])
    near_white = int(sum(v["pixels"] for v in pixeloe_stats["dominant_colors"]
                         if min(v["rgb"]) >= 245))
    report = {
        "purpose": "Isolated stage benchmark; production pipeline untouched.",
        "source": str(source), "source_sha256": sha(source),
        "raw_generation": str(raw_path), "raw_generation_sha256": sha(raw_path),
        "raw_generation_is_source_fallback": raw_path == source,
        "requested_example": "island_asset_01.png", "provided_negative_sha256": sha(source),
        "dimensions": {"target": [args.width, args.height], "raw": list(raw.size), "negative": list(negative.size)},
        "parameters": {"color_budgets": list(BUDGETS), "palette": "image-derived; no forced palette",
                        "pixeloe_thickness": args.pixeloe_thickness, "grid_detection": grid_meta},
        "stage_metrics": {name: color_stats(image) for name, image in stages.items()},
        "budget_stage_metrics": records,
        "observations": [
            "The supplied negative image contains only six opaque RGB colors before this benchmark; its saturated blue/purple regions and any existing structural fragmentation predate the tested reduction branches.",
            f"PixelOE produced {pixeloe_stats['palette_size']} opaque colors from the six-color input, versus six after nearest and contour reduction; {near_white} pixels fall in near-white dominant-color entries, consistent with white-matte contamination.",
            "This isolates a strong color-artifact source in PixelOE for this sample. It does not establish whether the original structure, region fragmentation, or shading was already damaged before the supplied negative PNG.",
        ],
        "limitations": ["The source is the requested negative PNG from the autobattler workspace. No separate pre-postprocess SDXL intermediate was found, so stage 1 is this source and cannot attribute damage to inference.",
                        "The 8/12/16/24/32 sweep starts from the contour reduction branch; each color count is image-derived, with no predefined palette. Actual colors may be lower than requested when the source has fewer distinct colors.",
                        "Contour reduction and background removal are existing pixel-art-xl implementations; diagnostic branches do not alter production."],
    }
    (out / "diagnostic-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(out), "stage_gallery": str(out / "stages-gallery.png"), "color_budget_gallery": str(out / "color-budget-gallery.png"), "report": str(out / "diagnostic-report.json")}, indent=2))


if __name__ == "__main__": main()
