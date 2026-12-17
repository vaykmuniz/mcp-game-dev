---
name: asset-art-direction
description: Select the appropriate workspace tool for game asset requests and coordinate generation, post-processing, review, and export.
---

# Game asset tool selection

Select the tool by requested asset and prefer local free generation when it can meet the request:

- **Pixel Art XL**: local artistic generation, concept exploration, style variants, and static characters or creatures.
- **Pixelbolt**: local deterministic procedural effects, particles, projectiles, magic, and recipe-based animations.
- **Aseprite**: pixel-level edits, frame manipulation, palette adjustment, layer organization, inspection, and export.
- **Existing post-processing pipeline**: normalization, adaptive color ramps in OKLab, palette quantization, downscaling when needed, and technical/artistic validation.

Use existing approved individual sprites in `game-sprites/` when available, otherwise `game-assets/neuronio-game/`. Do not use contact sheets as subject references. Keep characters at 64×64 per frame by default; allow 16×16, 32×32 and 128×128 when the asset needs them. Target a configurable palette of up to 12 colors, binary transparency, clean silhouette/outline, shared animation palette, stable origin and foot anchor, no unwanted antialiasing, and nearest-neighbor playback. Do not apply downscaling or quantization again when the asset already meets its constraints.

Write new work under `outputs/`; never overwrite approved assets. For Godot animations, preserve individual PNG frames, a spritesheet, GIF preview and JSON metadata; use Godot SpriteFrames when the tool can produce it. Record references, seeds and generation settings. Inspect the source and final-size output before approval.
