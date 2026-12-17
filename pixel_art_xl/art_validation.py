"""Conservative publication gate for generated transparent game sprites."""
from collections import deque

import numpy as np


def _components(mask):
    height, width = mask.shape
    seen = np.zeros(mask.shape, dtype=bool)
    sizes = []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        seen[y, x] = True
        queue = deque([(y, x)])
        count = 0
        while queue:
            cy, cx = queue.popleft()
            count += 1
            for ny, nx in ((cy-1,cx),(cy+1,cx),(cy,cx-1),(cy,cx+1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    queue.append((ny, nx))
        sizes.append(count)
    return sorted(sizes, reverse=True)


def validate_artistic_sprite(image, width=128, height=128):
    """Return hard checks and conservative visual-review flags.

    Connected components are only a proxy for multiple subjects. A human visual
    review remains mandatory before treating the composition as approved.
    """
    data = np.asarray(image.convert("RGBA"))
    alpha = data[..., 3]
    opaque = alpha >= 128
    ys, xs = np.nonzero(opaque)
    area = int(opaque.sum())
    occupancy = area / (image.width * image.height)
    binary = set(map(int, np.unique(alpha))) <= {0, 255}
    bounds = ([int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)] if area else None)
    margin = (min(bounds[0], bounds[1], image.width-bounds[2], image.height-bounds[3]) if bounds else 0)
    luminance = (data[..., :3] @ np.array([.2126, .7152, .0722], dtype=np.float32))[opaque]
    contrast = float(np.percentile(luminance, 90)-np.percentile(luminance, 10)) if area else 0.0
    components = _components(opaque)
    significant = [size for size in components if size >= max(8, int(area * .02))]
    checks = {
        "dimensions": image.size == (width, height),
        "binary_alpha": binary,
        "transparent_background": bool((alpha == 0).any()),
        "nonempty": area > 0,
        "occupancy": .04 <= occupancy <= .82,
        "clear_margin": margin >= 4,
        "contrast": contrast >= 18,
        "component_count_screen": len(significant) <= 2,
    }
    blocking = [name for name in ("dimensions", "binary_alpha", "transparent_background", "nonempty",
                                  "occupancy", "clear_margin", "contrast", "component_count_screen")
                if not checks[name]]
    return {
        "status": "candidate_rejection" if blocking else "passes_automated_screen",
        "checks": checks,
        "blocking_reasons": blocking,
        "metrics": {
            "width": image.width, "height": image.height, "opaque_pixels": area,
            "occupancy": round(occupancy, 4), "alpha_values": sorted(set(map(int, np.unique(alpha)))),
            "bounds": bounds, "minimum_margin_px": int(margin), "luminance_p90_p10": round(contrast, 2),
            "connected_components": len(components), "significant_components": len(significant),
            "significant_component_sizes": significant,
        },
        "limitations": [
            "Connected components are only a multiple-subject screening proxy; they do not identify character count.",
            "Automated checks cannot approve anatomy, silhouette readability or artistic quality.",
            "A human must inspect the native 128x128 image and nearest-neighbor preview before production use.",
        ],
        "visual_review_required": True,
    }
