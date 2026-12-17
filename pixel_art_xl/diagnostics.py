"""Reproducible diagnostic reports for Pixel Art XL generations."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .images import asset_path


def metrics(path):
    image = Image.open(path).convert("RGBA")
    a = np.asarray(image)
    mask = a[..., 3] >= 128
    colors = np.unique(a[mask, :3], axis=0) if mask.any() else np.empty((0, 3))
    lum = (a[..., :3] @ np.array([.2126, .7152, .0722]))[mask]
    p = np.pad(mask, 1)
    neighbors = sum(p[1+dy:1+dy+mask.shape[0], 1+dx:1+dx+mask.shape[1]] for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)))
    ys, xs = np.nonzero(mask)
    return {"width": image.width, "height": image.height, "opaque_pixels": int(mask.sum()),
            "colors": int(len(colors)), "alpha_values": [int(x) for x in np.unique(a[..., 3])],
            "semi_transparent_pixels": int(((a[..., 3] > 0) & (a[..., 3] < 255)).sum()),
            "isolated_pixels": int((mask & (neighbors == 0)).sum()),
            "occupancy": round(float(mask.mean()), 5),
            "bounds": [int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)] if len(xs) else None,
            "luminance_mean": round(float(lum.mean()), 2) if len(lum) else None,
            "luminance_stddev": round(float(lum.std()), 2) if len(lum) else None,
            "contrast_p90_p10": round(float(np.percentile(lum, 90)-np.percentile(lum, 10)), 2) if len(lum) else None}


def comparison(directory):
    names = ["00_reference.png", "01_raw_generation.png", "02_background_removed.png", "03_resized.png",
             "04_palette_quantized.png", "05_post_processed.png", "06_final_sprite.png"]
    existing = [(n, Image.open(directory/n).convert("RGBA")) for n in names if (directory/n).exists()]
    cell = 256
    sheet = Image.new("RGB", (cell*len(existing), cell+32), "#303030")
    draw = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(existing):
        scale = max(1, min(cell // im.width, cell // im.height))
        im = im.resize((im.width*scale, im.height*scale), Image.Resampling.NEAREST)
        x = i*cell + (cell-im.width)//2
        sheet.paste(im.convert("RGB"), (x, 28), im.getchannel("A"))
        draw.text((i*cell+4, 6), name, fill="white")
    sheet.save(directory/"comparison.png", format="PNG")


def report(directory, result, options):
    artifacts = [p for p in sorted(directory.glob("*.png")) if p.name != "comparison.png"]
    data = {"created_utc": datetime.now(timezone.utc).isoformat(), "parameters": options,
            "generation": result, "artifacts": {p.name: metrics(p) for p in artifacts},
            "pipeline_order": ["model generation", "optional background removal", "grid normalization", "palette quantization", "optional mask composite"],
            "limitations": ["Automated metrics do not assess concept readability, lighting intent, anatomy or artistic quality."]}
    (directory/"metadata.json").write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str)+"\n", encoding="utf-8")
    comparison(directory)
    lines = ["# Pixel Art XL diagnostic", "", f"Created: {data['created_utc']}", "", "## Parameters", "", "```json", json.dumps(options, ensure_ascii=False, indent=2, default=str), "```", "", "## Artifact metrics", ""]
    lines += [f"- **{name}**: {m['width']}×{m['height']}, {m['colors']} colors, {m['opaque_pixels']} opaque pixels, {m['isolated_pixels']} isolated pixels, occupancy {m['occupancy']}" for name,m in data["artifacts"].items()]
    lines += ["", "## Interpretation limits", "", "Metrics are screening signals only; inspect comparison.png at native pixel scale before drawing artistic conclusions.", ""]
    (directory/"report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--profile", default="neuronio")
    parser.add_argument("--reference")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--width", type=int, default=32)
    parser.add_argument("--height", type=int, default=48)
    parser.add_argument("--steps", type=int)
    parser.add_argument("--guidance", type=float)
    parser.add_argument("--lora-strength", type=float)
    parser.add_argument("--reference-strength", type=float)
    parser.add_argument("--native-resolution", type=int, choices=(512, 640, 768, 896, 1024))
    parser.add_argument("--sampler", choices=("euler", "lcm"), default="euler")
    parser.add_argument("--no-postprocess", action="store_true")
    args = parser.parse_args()
    from .engine import Engine
    from .weights import BASE, PIXEL, LCM, VAE, IP, model_path
    from .profiles import load_profile
    profile = load_profile(args.profile)
    root = Path("outputs/diagnostics") / f"{args.name}-{args.seed}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    diagnostic_dir = asset_path(str(root))
    model_ids = [BASE, PIXEL, LCM, VAE] + ([IP] if args.reference or profile.reference_images else [])
    model_hashes = {}
    for model_id in model_ids:
        model_root = model_path(model_id)
        files = sorted(p for p in model_root.rglob("*") if p.is_file()) if model_root.exists() else []
        model_hashes[model_id] = {"path": str(model_root), "files": len(files),
                                  "sha256": sha256("".join(f"{p.relative_to(model_root)}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in files).encode()).hexdigest()}
    options = vars(args).copy()
    if args.native_resolution is not None:
        os.environ["PIXEL_ART_XL_NATIVE_RESOLUTION"] = str(args.native_resolution)
    engine = Engine()
    result = engine.render(args.prompt, profile=args.profile, width=args.width, height=args.height,
                             reference_image=args.reference, seed=args.seed, steps=args.steps,
                             guidance_scale=args.guidance, lora_strength=args.lora_strength,
                             reference_strength=args.reference_strength, sampler=args.sampler, transparent=True,
                             diagnostic_dir=str(diagnostic_dir), postprocess=not args.no_postprocess)[0]
    if args.reference:
        from .images import read_image
        read_image(args.reference).save(diagnostic_dir/"00_reference.png", format="PNG")
    options["effective_settings"] = __import__("dataclasses").asdict(engine._hardware())
    options.update({"model_hashes": model_hashes, "environment": {
        "PIXEL_ART_XL_DEVICE": os.getenv("PIXEL_ART_XL_DEVICE"),
        "PIXEL_ART_XL_OFFLOAD": os.getenv("PIXEL_ART_XL_OFFLOAD"),
        "PIXEL_ART_XL_NATIVE_RESOLUTION": os.getenv("PIXEL_ART_XL_NATIVE_RESOLUTION")}})
    report(diagnostic_dir, result, options)
    print(result["diagnostic_dir"])


if __name__ == "__main__":
    main()
