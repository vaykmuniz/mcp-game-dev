"""Inventory and production helpers for the curated Neuronio sprite collection."""
from collections import Counter
from hashlib import sha256
from functools import lru_cache
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from .images import ASSETS, asset_name, asset_path, normalize, palette_colors, quantize, read_image
from .weights import ROOT

PROFILE_PATH = ROOT / 'profiles' / 'neuronio-identity.json'
CANDIDATES = ('orange-warrior.aseprite', 'orange-warrior-walk-sheet.png', 'minions.aseprite', 'minions2.aseprite', 'minions-warrior-walk.aseprite')
CATEGORIES = {'minions': 'character', 'enemy': 'creature', 'torres': 'building', 'boss': 'boss', 'icons': 'icon', 'map': 'environment', 'narrative': 'narrative'}


def identity():
    return json.loads(PROFILE_PATH.read_text(encoding='utf-8'))


def sources():
    root = ASSETS / 'neuronio-game'
    return sorted([p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in ('.png', '.ase', '.aseprite')] + [ASSETS / n for n in CANDIDATES if (ASSETS / n).exists()])


def category(path):
    parts = path.relative_to(ASSETS).parts
    return CATEGORIES.get(parts[1], 'other') if parts[0] == 'neuronio-game' and len(parts) > 1 else 'character'


def image_metrics(image):
    data = np.asarray(image.convert('RGBA'))
    alpha = data[:, :, 3]
    mask = alpha >= 128
    pixels = data[mask, :3]
    colors, counts = np.unique(pixels, axis=0, return_counts=True) if len(pixels) else (np.empty((0, 3), dtype=np.uint8), np.array([]))
    order = np.argsort(-counts, kind='stable')
    ys, xs = np.nonzero(mask)
    bounds = [int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)] if len(xs) else None
    isolated = 0
    if mask.size:
        padded = np.pad(mask, 1)
        neighbors = sum(padded[1+dy:1+dy+mask.shape[0], 1+dx:1+dx+mask.shape[1]].astype(np.uint8) for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)))
        isolated = int((mask & (neighbors == 0)).sum())
    clusters = None
    if max(image.size) <= 128 and len(colors) <= 64:
        visited = np.zeros(mask.shape, dtype=bool)
        sizes = []
        for y, x in zip(ys, xs):
            if visited[y, x]:
                continue
            rgb = data[y, x, :3].copy()
            stack = [(int(y), int(x))]
            visited[y, x] = True
            size = 0
            while stack:
                cy, cx = stack.pop()
                size += 1
                for ny, nx in ((cy-1,cx), (cy+1,cx), (cy,cx-1), (cy,cx+1)):
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not visited[ny, nx] and np.array_equal(data[ny, nx, :3], rgb):
                        visited[ny, nx] = True
                        stack.append((ny, nx))
            sizes.append(size)
        clusters = {'count': len(sizes), 'single_pixel': sizes.count(1), 'largest': max(sizes, default=0)}
    return {'width': image.width, 'height': image.height, 'colors': len(colors),
            'palette': ['#%02x%02x%02x' % tuple(colors[i]) for i in order[:256]],
            'alpha_values': [int(v) for v in np.unique(alpha)], 'bounds': bounds,
            'margins': [bounds[0], bounds[1], image.width-bounds[2], image.height-bounds[3]] if bounds else None,
            'opaque_pixels': int(mask.sum()), 'isolated_pixels': isolated, 'color_clusters_4_connected': clusters}


@lru_cache(maxsize=1)
def inventory():
    records, errors, seen = [], [], {}
    for path in sources():
        name = asset_name(path)
        try:
            digest = sha256(path.read_bytes()).hexdigest()
            record = {'path': name, 'category': category(path), 'sha256': digest, 'duplicate_of': seen.get(digest)}
            seen.setdefault(digest, name)
            if path.suffix.lower() == '.png':
                with Image.open(path) as image:
                    record.update(image_metrics(image))
                # Large artwork and likely sheets must be reviewed and cropped before use.
                record['kind'] = 'sprite_candidate' if max(record['width'], record['height']) <= 128 and record['colors'] <= 64 and 'sheet' not in path.stem.lower() else 'sheet_or_artwork'
            else:
                with path.open('rb') as stream:
                    header = stream.read(128)
                if len(header) < 128 or struct.unpack_from('<H', header, 4)[0] != 0xA5E0:
                    raise ValueError('Invalid Aseprite header')
                frames, width, height, depth = struct.unpack_from('<HHHH', header, 6)
                record.update(kind='aseprite_document', frames=frames, width=width, height=height, color_depth=depth,
                              note='Document metadata only; export frames in Aseprite before visual or palette analysis.')
            records.append(record)
        except (OSError, ValueError, struct.error) as exc:
            errors.append({'path': name, 'error': str(exc)})
    sprites = [r for r in records if r['kind'] == 'sprite_candidate' and not r['duplicate_of']]
    sizes = Counter(f"{r['width']}x{r['height']}" for r in sprites)
    colors = Counter(r['colors'] for r in sprites)
    return {'sources': len(records), 'sprites': len(sprites), 'sizes': dict(sizes.most_common()),
            'color_counts': dict(colors.most_common()), 'records': records, 'errors': errors,
            'limitations': ['Canvas dimensions do not establish individual frame bounds.', 'Aseprite documents are inventoried but frames require export.', 'Perspective, outline and shading require visual review.']}


def references(category_name=None, query='', limit=4):
    if not 1 <= limit <= 16:
        raise ValueError('limit must be 1–16')
    records = [r for r in inventory()['records'] if r['kind'] == 'sprite_candidate' and not r['duplicate_of']]
    if category_name:
        records = [r for r in records if r['category'] == category_name]
    terms = query.casefold().split()
    records.sort(key=lambda r: (-sum(t in r['path'].casefold() for t in terms), r['path']))
    return records[:limit]


def extract_palette(paths, limit=16):
    if not paths or not 1 <= limit <= 256:
        raise ValueError('Supply at least one PNG and a limit of 1–256.')
    counts = Counter()
    for path in paths:
        image = read_image(path)
        data = np.asarray(image)
        colors, freq = np.unique(data[data[:, :, 3] >= 128, :3], axis=0, return_counts=True)
        counts.update({tuple(map(int, color)): int(n) for color, n in zip(colors, freq)})
    if not counts:
        raise ValueError('References have no opaque pixels.')
    return ['#%02x%02x%02x' % color for color, _ in counts.most_common(limit)]


def downscale(image, width, height, method='grid', cleanup=False, palette=None, color_limit=20):
    if not 1 <= width <= 256 or not 1 <= height <= 256:
        raise ValueError('Dimensions must be between 1 and 256.')
    if method == 'nearest':
        result = image.convert('RGBA').resize((width, height), Image.Resampling.NEAREST)
        grid = None
    elif method == 'contour':
        # Choose the most represented opaque color in each source cell. This
        # prevents a narrow dark edge from winning a whole output pixel just
        # because the nearest-neighbor sample landed on it. Ties favor the
        # source pixel nearest the cell center, keeping stable edge placement.
        source = np.asarray(image.convert('RGBA'))
        source_h, source_w = source.shape[:2]
        alpha = image.convert('RGBA').getchannel('A').resize((width, height), Image.Resampling.NEAREST)
        out = np.zeros((height, width, 4), dtype=np.uint8)
        for y in range(height):
            y0, y1 = y * source_h // height, (y + 1) * source_h // height
            for x in range(width):
                x0, x1 = x * source_w // width, (x + 1) * source_w // width
                cell = source[y0:y1, x0:x1]
                opaque = cell[cell[:, :, 3] >= 128, :3]
                if not len(opaque):
                    continue
                colors, counts = np.unique(opaque, axis=0, return_counts=True)
                winners = colors[counts == counts.max()]
                if len(winners) == 1:
                    out[y, x, :3] = winners[0]
                else:
                    cy, cx = (y0 + y1 - 1) / 2, (x0 + x1 - 1) / 2
                    samples = cell[:, :, :3]
                    ys, xs = np.indices(samples.shape[:2])
                    distances = (ys + y0 - cy) ** 2 + (xs + x0 - cx) ** 2
                    center_colors = samples[distances == distances.min()]
                    out[y, x, :3] = next((color for color in center_colors if np.any(np.all(winners == color, axis=1))), winners[0])
        out[:, :, 3] = np.asarray(alpha)
        result, grid = Image.fromarray(out), None
    elif method == 'grid':
        result, grid = normalize(image, width, height)
    elif method == 'dominant':
        data = np.asarray(image.convert('RGBA'))
        if width > image.width or height > image.height:
            raise ValueError('Dominant-block method only supports reduction.')
        out = np.zeros((height, width, 4), dtype=np.uint8)
        for y in range(height):
            for x in range(width):
                cell = data[y*image.height//height:(y+1)*image.height//height, x*image.width//width:(x+1)*image.width//width].reshape(-1, 4)
                opaque = cell[cell[:, 3] >= 128, :3]
                if len(opaque)*2 >= len(cell) and len(opaque):
                    colors, counts = np.unique(opaque, axis=0, return_counts=True)
                    out[y, x, :3] = colors[counts.argmax()]
                    out[y, x, 3] = 255
        result, grid = Image.fromarray(out), None
    elif method == 'pixeloe':
        from .pixelization import pixelize_rgba

        result, grid = pixelize_rgba(image, width, height), None
    else:
        raise ValueError('method must be nearest, contour, dominant, grid or pixeloe')
    result = quantize(result, palette_colors(palette) if palette is not None else None, limit=color_limit)
    if cleanup:
        data = np.array(result)
        mask = data[:, :, 3] > 0
        p = np.pad(mask, 1)
        neighbors = sum(p[1+dy:1+dy+mask.shape[0], 1+dx:1+dx+mask.shape[1]].astype(np.uint8) for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)))
        data[mask & (neighbors == 0)] = 0
        result = Image.fromarray(data)
    return result, grid


def validate(image, width=None, height=None, palette=None):
    metrics = image_metrics(image)
    allowed = set(c.lower().lstrip('#') for c in palette) if palette else None
    data = np.asarray(image.convert('RGBA'))
    unique = np.unique(data[data[:, :, 3] >= 128, :3], axis=0)
    outside = ['#%02x%02x%02x' % tuple(c) for c in unique
               if allowed is not None and ('%02x%02x%02x' % tuple(c)) not in allowed]
    checks = {'dimensions': (width is None or image.width == width) and (height is None or image.height == height),
              'binary_alpha': set(metrics['alpha_values']) <= {0, 255}, 'nonempty': metrics['opaque_pixels'] > 0,
              'palette': not outside if allowed is not None else None}
    return {'metrics': metrics, 'checks': checks, 'outside_palette': outside, 'visual_review_required': True}
