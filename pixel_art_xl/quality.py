"""Color and transparency fidelity measurements for post-processing reviews."""
import numpy as np
from PIL import Image

from .images import _oklab


def color_fidelity(reference: Image.Image, result: Image.Image) -> dict:
    """Compare a processed image with a nearest-neighbor reference at result size."""
    target = result.convert("RGBA")
    baseline = reference.convert("RGBA").resize(target.size, Image.Resampling.NEAREST)
    before = np.asarray(baseline)
    after = np.asarray(target)
    before_mask = before[..., 3] >= 128
    after_mask = after[..., 3] >= 128
    before_colors = np.unique(before[before_mask, :3], axis=0)
    after_colors, after_counts = np.unique(after[after_mask, :3], axis=0, return_counts=True)
    common = before_mask & after_mask
    before_rgb = before[common, :3]
    after_rgb = after[common, :3]
    before_lab = _oklab(before_rgb) if len(before_rgb) else np.empty((0, 3))
    after_lab = _oklab(after_rgb) if len(after_rgb) else np.empty((0, 3))
    delta = np.linalg.norm(before_lab - after_lab, axis=1) if len(before_lab) else np.array([])
    luminance_before = (before[..., :3] @ np.array([.2126, .7152, .0722]))[before_mask] / 255
    luminance_after = (after[..., :3] @ np.array([.2126, .7152, .0722]))[after_mask] / 255
    alpha_union = int((before_mask | after_mask).sum())
    alpha_iou = float((before_mask & after_mask).sum() / alpha_union) if alpha_union else 1.0
    dominant_share = float(after_counts.max() / after_mask.sum()) if after_mask.any() else 0.0
    luma_before_std = float(luminance_before.std()) if len(luminance_before) else 0.0
    luma_after_std = float(luminance_after.std()) if len(luminance_after) else 0.0
    collapsed = bool(
        len(before_colors) >= 16 and len(after_colors) <= min(8, max(1, int(len(before_colors) * .05)))
        and dominant_share >= .80 and luma_before_std >= max(.03, luma_after_std * 1.4)
    )
    histogram_order = np.argsort(after_counts)[::-1][:16]
    return {
        "reference_size": list(reference.size), "result_size": list(result.size),
        "reference_colors_at_result_size": int(len(before_colors)),
        "result_colors": int(len(after_colors)),
        "dominant_color_share": round(dominant_share, 6),
        "luminance_stddev_reference": round(luma_before_std, 6),
        "luminance_stddev_result": round(luma_after_std, 6),
        "luminance_p90_p10_reference": round(float(np.percentile(luminance_before, 90) - np.percentile(luminance_before, 10)), 6) if len(luminance_before) else 0.0,
        "luminance_p90_p10_result": round(float(np.percentile(luminance_after, 90) - np.percentile(luminance_after, 10)), 6) if len(luminance_after) else 0.0,
        "mean_oklab_error": round(float(delta.mean()), 6) if len(delta) else 0.0,
        "p95_oklab_error": round(float(np.percentile(delta, 95)), 6) if len(delta) else 0.0,
        "transparency_iou": round(alpha_iou, 6),
        "alpha_values": [int(v) for v in np.unique(after[..., 3])],
        "colors_not_in_reference": int(sum(not np.any(np.all(before_colors == color, axis=1)) for color in after_colors)),
        "dominant_colors": [
            {"hex": "#%02X%02X%02X" % tuple(map(int, after_colors[i])), "pixels": int(after_counts[i])}
            for i in histogram_order
        ],
        "color_collapse_detected": collapsed,
    }
