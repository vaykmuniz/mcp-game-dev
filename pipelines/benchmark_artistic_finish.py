"""Compare archived sprite post-processors without rerunning SDXL inference."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pixel_art_xl.artistic_finish import PALETTE_BUDGETS, finish_sprite  # noqa: E402
from pixel_art_xl.collection import image_metrics, quantize  # noqa: E402
from pixel_art_xl.pixelization import pixelize_rgba  # noqa: E402

OUT = ROOT / "outputs" / "experimental-pixel-finish-20261215-run7"
SIZES = (32, 64, 128)
METHODS = ("nearest", "pixeloe", "experimental")
THICKNESS = 2


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_sources():
    prior = json.loads((ROOT / "outputs/diagnostics/artistic-mcp-e2e-20261214-final/report.json").read_text())
    moth_record = next(item for item in prior["records"] if item["name"] == "moon-moth-creature")
    moth_result = moth_record["result"]
    if moth_result.get("post_review_publication_status") != "passes_automated_screen":
        raise RuntimeError("The archived moon moth reference is no longer marked as accepted.")
    source = ROOT / moth_result["original_path"]
    accepted_png = ROOT / moth_result["path"]
    mask = OUT / "masks" / "moon-moth-creature-alpha.png"
    mask.parent.mkdir(parents=True, exist_ok=True)
    if not mask.exists():
        alpha = Image.open(accepted_png).convert("RGBA").getchannel("A")
        with Image.open(source) as raw:
            alpha = alpha.resize(raw.size, Image.Resampling.NEAREST)
        alpha.save(mask)
    return {"moon-moth-seed-867302": {
        "subject": "creature", "source": source, "mask": mask,
        "seed": moth_result["seed"], "positive_reference": ROOT / moth_result["path"],
    }}


def make_sprite(source, mask_path, width, height, method, budget):
    image = Image.open(source).convert("RGBA")
    mask_image = Image.open(mask_path).convert("RGBA")
    mask = mask_image.getchannel("A")
    if mask.getextrema() == (255, 255):
        mask = mask_image.convert("L")
    if image.size != mask.size:
        raise ValueError(f"Raw image and mask dimensions differ: {source}")
    image.putalpha(mask)
    if method == "nearest":
        result = image.resize((width, height), Image.Resampling.NEAREST)
    elif method == "pixeloe":
        result = pixelize_rgba(image, width, height, thickness=3)
    else:
        return finish_sprite(image, width, height, palette_colors=budget,
                             outline_thickness=THICKNESS, remove_isolated=True)
    # Keep color budgets comparable across all three methods.
    result = quantize(result, None, limit=budget, lightness_weight=1.35)
    data = np.asarray(result.convert("RGBA")).copy()
    alpha = image.getchannel("A").resize((width, height), Image.Resampling.NEAREST)
    data[..., 3] = np.where(np.asarray(alpha) >= 128, 255, 0)
    data[data[..., 3] == 0] = 0
    return Image.fromarray(data)


def contact_sheet(sprites, width, height, scale, budgets, output):
    margin, label_h = 8, 22
    tile_w, tile_h = width * scale, height * scale
    cell_w, cell_h = max(tile_w, 180), max(tile_h, 64)
    sheet = Image.new("RGBA", (margin + (cell_w + margin) * 3,
                               margin + (cell_h + label_h + margin) * len(budgets)), "#45484f")
    draw = ImageDraw.Draw(sheet)
    for row, budget in enumerate(budgets):
        y = margin + row * (cell_h + label_h + margin)
        draw.text((margin, y + 2), f"{budget} colors", fill="white")
        for column, method in enumerate(METHODS):
            x = margin + column * (cell_w + margin)
            draw.text((x, y + label_h - 2), method, fill="white")
            sprite = sprites[(budget, method)]
            if scale > 1:
                sprite = sprite.resize((tile_w, tile_h), Image.Resampling.NEAREST)
            check = Image.new("RGBA", (tile_w, tile_h), "#777777")
            check.alpha_composite(sprite)
            sheet.alpha_composite(check, (x + (cell_w - tile_w) // 2,
                                          y + label_h + (cell_h - tile_h) // 2))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


def reference_sheet():
    refs = [
        ROOT / "exemples/game-assets/neuronio-game/minions/coragem.png",
        ROOT / "exemples/game-assets/neuronio-game/enemy/ansiedade.png",
        *(source["positive_reference"] for source in load_sources().values()),
    ]
    tile_w, tile_h, margin, columns = 192, 192, 10, 3
    row_count = (len(refs) + columns - 1) // columns
    sheet = Image.new("RGBA", (tile_w * columns + margin * (columns + 1),
                               tile_h * row_count + margin * (row_count + 1)), "#45484f")
    draw = ImageDraw.Draw(sheet)
    for index, path in enumerate(refs):
        with Image.open(path) as image:
            image = image.convert("RGBA")
            if max(image.size) <= 48:
                factor = min(8, 128 // max(image.size))
                image = image.resize((image.width * factor, image.height * factor), Image.Resampling.NEAREST)
            image.thumbnail((tile_w - 8, tile_h - 28), Image.Resampling.NEAREST)
        x, y = margin + index % columns * (tile_w + margin), margin + index // columns * (tile_h + margin)
        draw.text((x, y), path.stem[:24], fill="white")
        cell = Image.new("RGBA", (tile_w, tile_h), "#777777")
        cell.alpha_composite(image, ((tile_w - image.width) // 2, 24 + (tile_h - 24 - image.height) // 2))
        sheet.alpha_composite(cell, (x, y))
    sheet.save(OUT / "art-references.png")
    return refs


def verify_outputs(records):
    groups = {}
    for record in records:
        groups.setdefault((record["case"], record["size"], record["color_budget"]), []).append(record)
    same_masks = True
    for group in groups.values():
        alphas = [np.asarray(Image.open(ROOT / item["path"]).convert("RGBA").getchannel("A")) for item in group]
        same_masks &= all(np.array_equal(alphas[0], alpha) for alpha in alphas[1:])
    return {
        "all_alpha_binary": all(set(item["alpha_values"]) <= {0, 255} for item in records),
        "same_alpha_mask_across_methods": bool(same_masks),
        "all_color_budgets_respected": all(item["actual_colors"] <= item["color_budget"] for item in records),
        "mean_seconds_by_method": {
            method: round(float(np.mean([item["seconds"] for item in records if item["method"] == method])), 4)
            for method in METHODS
        },
    }


def main():
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite benchmark artifacts: {OUT}")
    OUT.mkdir(parents=True)
    sources = load_sources()
    refs = reference_sheet()
    records = []
    for case, details in sources.items():
        raw, mask = details["source"], details["mask"]
        for size in SIZES:
            outputs = {}
            for budget in PALETTE_BUDGETS:
                for method in METHODS:
                    started = time.perf_counter()
                    sprite = make_sprite(raw, mask, size, size, method, budget)
                    elapsed = round(time.perf_counter() - started, 4)
                    path = OUT / "sprites" / case / f"{size}" / f"{budget}" / f"{method}.png"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    sprite.save(path)
                    outputs[(budget, method)] = sprite
                    metrics = image_metrics(sprite)
                    records.append({"case": case, "subject": details["subject"],
                                    "seed": details["seed"], "size": size,
                                    "color_budget": budget, "method": method,
                                    "seconds": elapsed, "path": str(path.relative_to(ROOT)),
                                    "actual_colors": metrics["colors"],
                                    "alpha_values": metrics["alpha_values"],
                                    "opaque_pixels": metrics["opaque_pixels"],
                                    "isolated_pixels": metrics["isolated_pixels"],
                                    "bounds": metrics["bounds"]})
            for scale, suffix in ((1, "native"), (4, "nearest-4x")):
                gallery = OUT / "galleries" / case / f"{size}-{suffix}.png"
                contact_sheet(outputs, size, size, scale, PALETTE_BUDGETS, gallery)

    report = {
        "purpose": "experimental post-process comparison; SDXL inference was not run",
        "sources": {case: {"subject": item["subject"],
                              "raw": str(item["source"].relative_to(ROOT)),
                              "raw_sha256": sha256(item["source"]),
                              "alpha_mask": str(item["mask"].relative_to(ROOT)),
                              "mask_sha256": sha256(item["mask"]),
                              "seed": item["seed"],
                              "positive_reference": str(item["positive_reference"].relative_to(ROOT))}
                    for case, item in sources.items()},
        "art_references": [{"path": str(path.relative_to(ROOT)), "sha256": sha256(path)} for path in refs],
        "resolutions": SIZES, "palette_budgets": PALETTE_BUDGETS,
        "methods": METHODS, "experimental_outline_thickness": THICKNESS,
        "palette_lightness_weight": 1.35,
        "notes": ["Nearest and PixelOE baselines use the same palette budgets as the experimental pipeline.",
                  ("The experimental pipeline uses PixelOE contrast-aware reduction, independent binary-alpha "
                   "sampling, Oklab-nearest median-cut palette mapping, and interior-singleton cleanup."),
                  "Silhouette masks are identical nearest-sampled masks for all methods.",
                  "Visual inspection is required; automated metrics do not establish hand-authored quality."],
        "verification": verify_outputs(records),
        "records": records,
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(OUT.relative_to(ROOT)), "sprites": len(records),
                      "galleries": len(SIZES) * len(sources) * 2,
                      "reference_sheet": str((OUT / "art-references.png").relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
