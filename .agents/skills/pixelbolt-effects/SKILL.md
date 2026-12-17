---
name: pixelbolt-effects
description: Create deterministic procedural pixel-art effects, particles, projectiles, auras, magic, impacts, healing effects, transitions, and animated environment assets with Pixelbolt.
---

# Pixelbolt procedural effects

Use the local official Pixelbolt MCP for deterministic procedural effects and editable animation recipes. Prefer it for explosions, projectiles, particles, auras, spell effects, impacts, healing, transitions, animated scenery, and supported procedural creature motion. Do not use it for painterly concept art or image-model generation.

Use `pixel_help` to discover recipe, FX, fluid, wave, pose, and export options. Author or adapt a recipe with an explicit seed and palette; set canvas resolution, frame count/durations, FPS where the export format supports it, direction, intensity, loop behavior, and transparency only where the source type exposes those controls. Do not invent unsupported fields. Validate the recipe and inspect each frame before publishing.

Use `game-sprites/` as the preferred visual reference collection when present; otherwise select individual approved PNG references from `game-assets/neuronio-game/`. Pixelbolt recipes are procedural authoring, not image-to-image conditioning. Write generated work under `outputs/pixelbolt/`, never over approved assets. Keep the editable recipe, seed and export metadata with the output.

Export PNG frames, a PNG spritesheet, atlas JSON, GIF preview, and Godot 4 SpriteFrames resources when animations are present. Keep pixel dimensions at the authored resolution and use nearest-neighbor in Godot. Preserve binary alpha and the intended palette; send failures to the existing art post-processing and validation pipeline only when required. Do not requantize or downscale a compliant result.
