"""Recover pixel cells and make production RGBA sprites from generated artwork."""
from io import BytesIO
from pathlib import Path
import re
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .weights import ROOT

ASSETS = (ROOT / "exemples" / "game-assets").resolve()
OUTPUTS = ROOT.resolve() / "outputs"
BACKGROUND_TOLERANCE = 44


def asset_path(name: str) -> Path:
    relative = Path(name)
    if relative.parts[:1] == ("outputs",):
        base = OUTPUTS
        relative = Path(*relative.parts[1:])
    else:
        base = ASSETS
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise ValueError("Use a path inside exemples/game-assets or outputs.")
    return path


def asset_name(path: Path) -> str:
    if path.is_relative_to(OUTPUTS):
        return (Path("outputs") / path.relative_to(OUTPUTS)).as_posix()
    return path.relative_to(ASSETS).as_posix()


def read_image(name: str) -> Image.Image:
    with Image.open(asset_path(name)) as image:
        return ImageOps.exif_transpose(image).convert("RGBA")


def png_bytes(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def save(image: Image.Image, name: str | None, label: str) -> str:
    path = asset_path(name or f"outputs/{label}-{uuid4().hex[:12]}.png")
    if path.suffix.lower() != ".png":
        raise ValueError("Output path must end in .png.")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Publish only complete files and never overwrite the existing sprite.
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as stream:
            image.save(stream, "PNG")
        path.hardlink_to(temporary)
    finally:
        temporary.unlink(missing_ok=True)
    return asset_name(path)


def palette_colors(value: str | list[str] | None) -> np.ndarray | None:
    if value is None:
        return None
    # Profiles and internal callers may already provide an RGB ndarray. Keep
    # this path separate from textual palette parsing, which expects hex codes.
    if isinstance(value, np.ndarray):
        colors = np.asarray(value)
        if colors.ndim != 2 or colors.shape[1] != 3 or not 1 <= len(colors) <= 256:
            raise ValueError("Palette arrays must contain 1–256 RGB colors.")
        if not np.issubdtype(colors.dtype, np.number) or not np.isfinite(colors).all():
            raise ValueError("Palette array channels must be finite numbers.")
        if np.any(colors < 0) or np.any(colors > 255):
            raise ValueError("Palette array channels must be between 0 and 255.")
        return np.rint(colors).astype(np.uint8)
    if isinstance(value, str) and Path(value).suffix.lower() in {".gpl", ".hex"}:
        path = asset_path(value)
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        if path.suffix.lower() == ".gpl":
            if not lines or lines[0].strip() != "GIMP Palette":
                raise ValueError("Invalid GPL palette header.")
            codes = []
            for line in lines[1:]:
                match = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)(?:\s|$)", line)
                if match:
                    rgb = tuple(map(int, match.groups()))
                    if max(rgb) > 255:
                        raise ValueError("GPL color channels must be between 0 and 255.")
                    codes.append("%02x%02x%02x" % rgb)
            value = codes
        else:
            value = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith((";", "//"))]
    if isinstance(value, str):
        value = re.split(r"[,\s]+", value.strip())
    codes = list(dict.fromkeys(code.strip().removeprefix("#").lower() for code in value))
    if not 1 <= len(codes) <= 256 or any(not re.fullmatch(r"[0-9a-f]{6}", code) for code in codes):
        raise ValueError("Supply 1–256 RGB colors as RRGGBB or a GPL/HEX palette path.")
    return np.array([list(bytes.fromhex(code)) for code in codes], dtype=np.uint8)


def _flat_color(samples: np.ndarray, tolerance: int, minimum: int) -> np.ndarray | None:
    distances = np.abs(samples[:, None] - samples).max(axis=-1)
    closest = (distances <= tolerance).sum(axis=1).argmax()
    consistent = distances[closest] <= tolerance
    if int(consistent.sum()) < minimum:
        return None
    return np.median(samples[consistent], axis=0)


def _frame_bounds(data: np.ndarray, patch: int) -> tuple[np.ndarray | None, tuple[int, int, int, int]]:
    height, width = data.shape[:2]
    inset = min(height, width) // 16
    full = (0, 0, width, height)
    if inset < patch + 2:
        return None, full
    corners = (
        data[inset:inset + patch, inset:inset + patch, :3],
        data[-inset - patch:-inset, inset:inset + patch, :3],
        data[inset:inset + patch, -inset - patch:-inset, :3],
        data[-inset - patch:-inset, -inset - patch:-inset, :3],
    )
    center = _flat_color(np.array([np.median(corner, axis=(0, 1)) for corner in corners]), 18, 3)
    if center is None:
        return None, full
    close = np.abs(data[..., :3] - center).max(axis=-1) <= 18
    row_coverage = close[:, inset:-inset].mean(axis=1)
    col_coverage = close[inset:-inset, :].mean(axis=0)

    def margin(coverage):
        # An ornamental frame may leave a narrow strip of canvas outside the line.
        lines = np.flatnonzero(coverage[:inset] < 0.25)
        if len(lines) == 0:
            return 0
        for offset in range(int(lines[-1]) + 1, inset):
            if (coverage[offset:offset + 3] >= 0.85).all():
                return offset
        return 0

    left, top, right, bottom = map(margin, (col_coverage, row_coverage, col_coverage[::-1], row_coverage[::-1]))
    if all((left, top, right, bottom)):
        return center, (left, top, width - right, height - bottom)
    return None, full


def remove_background(image: Image.Image, tolerance: int = BACKGROUND_TOLERANCE,
                      background_color: str | None = None) -> Image.Image:
    """Remove a flat background connected to the frame. Existing alpha takes priority."""
    data = np.array(image.convert("RGBA"))
    if background_color is not None or data[..., 3].min() == 255:
        height, width = data.shape[:2]
        patch = max(1, min(height, width) // 32)
        corners = (data[:patch, :patch], data[-patch:, :patch],
                   data[:patch, -patch:], data[-patch:, -patch:])
        rgb = data[..., :3].astype(np.int16)
        if background_color is not None:
            center = palette_colors([background_color])[0]
            left, top, right, bottom = 0, 0, width, height
        else:
            center, (left, top, right, bottom) = _frame_bounds(data, patch)
            if center is None:
                samples = np.array([np.median(corner[..., :3], axis=(0, 1)) for corner in corners])
                center = _flat_color(samples, tolerance, 2)
        if center is not None:
            # When SDXL adds an outer frame, strip it at the flat inner margin.
            delta = np.abs(rgb[top:bottom, left:right] - center).max(axis=-1)
            eligible = ((delta <= tolerance) * 255).astype(np.uint8)
            frame = ImageOps.expand(Image.fromarray(eligible), border=1, fill=255)
            ImageDraw.floodfill(frame, (0, 0), 128)
            connected = np.asarray(frame)[1:-1, 1:-1] == 128
            data[:top, :, 3] = data[bottom:, :, 3] = 0
            data[:, :left, 3] = data[:, right:, 3] = 0
            data[top:bottom, left:right, 3][connected] = 0
    data[..., 3] = np.where(data[..., 3] >= 128, 255, 0)
    data[data[..., 3] == 0] = 0
    return Image.fromarray(data)


def _boundaries(data: np.ndarray, cells: int) -> tuple[np.ndarray, dict | None]:
    length = data.shape[1]
    ideal = np.linspace(0, length, cells + 1)
    if length < max(64, cells * 2):
        return ideal, None
    # Strong, repeating jumps distinguish a generated pixel lattice from texture.
    gradient = np.abs(np.diff(data.astype(np.int16), axis=1)).max(axis=-1)
    energy = np.maximum(gradient - 12, 0).mean(axis=0)
    frequency = np.arange(1, length)
    grids = {}
    for stride in range(3, min(25, length // 12)):
        phase_means = np.array([energy[frequency % stride == phase].mean() for phase in range(stride)])
        phase = int(phase_means.argmax())
        score = float((phase_means[phase] - phase_means.mean()) / (phase_means.mean() + 0.15))
        grids[stride] = (score, phase)
    if not grids:
        return ideal, None
    peak = max(grids, key=lambda stride: grids[stride][0])
    peak_score = grids[peak][0]
    if peak_score < 0.24:
        return ideal, None
    # A multiple of the native stride can score higher. Prefer a well-supported fundamental.
    stride = next(stride for stride in grids
                  if peak % stride == 0 and grids[stride][0] >= 0.65 * peak_score)
    score, phase = grids[stride]
    # Snap only near a target-cell boundary. Coarser source lattices keep the requested grid.
    if length / cells >= stride * 0.9:
        snapped = np.rint((ideal - phase) / stride) * stride + phase
        limit = (length / cells) * 0.30
        ideal[1:-1] = np.where(np.abs(snapped - ideal) <= limit, snapped, ideal)[1:-1]
    return ideal, {"stride": stride, "phase": phase, "confidence": round(score, 3)}


def normalize(image: Image.Image, width: int, height: int) -> tuple[Image.Image, dict]:
    data = np.asarray(image.convert("RGBA"))
    source_h, source_w = data.shape[:2]
    if (source_w, source_h) == (width, height):
        result = data.copy()
        result[result[..., 3] < 128] = 0
        result[result[..., 3] >= 128, 3] = 255
        return Image.fromarray(result), {"x": None, "y": None}
    if source_w < width or source_h < height:
        image = image.resize((max(source_w, width), max(source_h, height)), Image.Resampling.NEAREST)
        data = np.asarray(image.convert("RGBA"))
    x, grid_x = _boundaries(data, width)
    y, grid_y = _boundaries(data.transpose(1, 0, 2), height)
    # Aggregate cell coverage and pick a representative foreground color from each cell.
    # This avoids mixing transparent RGB or inventing antialiased intermediate pixels.
    x, y = np.rint(x).astype(int), np.rint(y).astype(int)
    result = np.zeros((height, width, 4), dtype=np.uint8)
    for row in range(height):
        for column in range(width):
            cell = data[y[row]:y[row + 1], x[column]:x[column + 1]].reshape(-1, 4)
            opaque = cell[cell[:, 3] >= 128, :3]
            if len(opaque) and 2 * len(opaque) >= len(cell):
                median = np.median(opaque, axis=0)
                selected = np.abs(opaque - median).sum(axis=1).argmin()
                result[row, column, :3] = opaque[selected]
                result[row, column, 3] = 255
    return Image.fromarray(result), {"x": grid_x, "y": grid_y}


def _oklab(colors: np.ndarray) -> np.ndarray:
    rgb = colors.astype(np.float32) / 255
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lms = linear @ np.array([[.41222147, .53633254, .05144599], [.21190350, .68069955, .10739696],
                             [.08830246, .28171884, .62997870]], dtype=np.float32).T
    return np.cbrt(lms) @ np.array([[.21045426, .79361779, -.00407205], [1.97799850, -2.42859221, .45059371],
                                    [.02590404, .78277177, -.80867577]], dtype=np.float32).T


def quantize(image: Image.Image, colors: np.ndarray | None = None, limit: int | None = None,
             lightness_weight: float = 1.0) -> Image.Image:
    if lightness_weight <= 0:
        raise ValueError('lightness_weight must be positive')
    if limit is not None and not 1 <= limit <= 256:
        raise ValueError('limit must be between 1 and 256')
    if colors is None and limit is None:
        return image.convert("RGBA").copy()
    data = np.array(image.convert("RGBA"))
    opaque = data[..., 3] >= 128
    data[~opaque] = 0
    data[opaque, 3] = 255
    if not opaque.any():
        return Image.fromarray(data)
    unique, inverse = np.unique(data[opaque, :3], axis=0, return_inverse=True)
    if colors is None:
        if len(unique) <= limit:
            return Image.fromarray(data)
        # Train the palette on opaque pixels alone and keep hard color clusters.
        pixels = Image.fromarray(data[opaque, :3][None, ...])
        colors = np.array(pixels.quantize(colors=limit).getpalette()[:limit * 3]).reshape(-1, 3)
    source, target = _oklab(unique), _oklab(colors)
    source[:, 0] *= lightness_weight
    target[:, 0] *= lightness_weight
    mapped = np.empty(len(unique), dtype=np.int32)
    for index in range(0, len(unique), 4096):
        distance = ((source[index:index + 4096, None] - target) ** 2).sum(axis=-1)
        mapped[index:index + 4096] = distance.argmin(axis=1)
    data[opaque, :3] = colors[mapped[inverse]]
    return Image.fromarray(data)


def finish(image: Image.Image, width: int, height: int, colors: np.ndarray | None = None,
           transparent: bool = True, quantize_limit: int | None = None) -> tuple[Image.Image, dict]:
    masked = remove_background(image) if transparent else image
    normalized, grid = normalize(masked, width, height)
    return quantize(normalized, colors, limit=quantize_limit), grid


def clean_isolated_color_pixels(image: Image.Image, max_oklab_distance: float = .045) -> Image.Image:
    """Repair only enclosed, low-contrast singleton color components.

    Silhouette pixels and high-contrast isolated details remain untouched.
    """
    data = np.asarray(image.convert("RGBA")).copy()
    opaque = data[..., 3] >= 128
    height, width = opaque.shape
    if height < 3 or width < 3 or not opaque.any():
        return Image.fromarray(data)
    colors, inverse, counts = np.unique(data[opaque, :3], axis=0, return_inverse=True, return_counts=True)
    ys, xs = np.nonzero(opaque)
    labels = np.full(opaque.shape, -1, dtype=np.int32)
    labels[ys, xs] = inverse
    lab = _oklab(data[..., :3].reshape(-1, 3)).reshape(height, width, 3)
    from collections import Counter, deque
    seen = np.zeros(opaque.shape, dtype=bool)
    for y0, x0 in zip(ys, xs):
        color_id = labels[y0, x0]
        if seen[y0, x0] or counts[color_id] > 2:
            continue
        seen[y0, x0] = True
        queue = deque([(int(y0), int(x0))])
        component = []
        while queue:
            y, x = queue.popleft()
            component.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < height and 0 <= nx < width and not seen[ny, nx] and labels[ny, nx] == color_id:
                    seen[ny, nx] = True
                    queue.append((ny, nx))
        if len(component) != 1:
            continue
        y, x = component[0]
        if y == 0 or x == 0 or y == height - 1 or x == width - 1:
            continue
        if not np.all(opaque[y - 1:y + 2, x - 1:x + 2]):
            continue
        neighbors = np.concatenate((data[y - 1:y + 2, x - 1:x + 2, :3].reshape(-1, 3)[:4],
                                    data[y - 1:y + 2, x - 1:x + 2, :3].reshape(-1, 3)[5:]))
        neighbor_colors, neighbor_counts = np.unique(neighbors, axis=0, return_counts=True)
        winner_index = int(neighbor_counts.argmax())
        winner = neighbor_colors[winner_index]
        distance = np.linalg.norm(lab[y, x] - _oklab(winner[None])[0])
        if neighbor_counts[winner_index] >= 6 and distance <= max_oklab_distance:
            data[y, x, :3] = winner
    return Image.fromarray(data)
