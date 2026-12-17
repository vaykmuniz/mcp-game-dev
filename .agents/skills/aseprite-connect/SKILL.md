---
name: aseprite-connect
description: Verify the native Aseprite and Pixel Art XL Streamable HTTP MCPs in Codex and use them together for pixel-art asset production.
---

# Connect the pixel art MCPs in Codex

In this WSL workspace, `aseprite` uses `http://127.0.0.1:8765/mcp` and `pixel-art-xl` uses `http://127.0.0.1:8766/mcp`. Check the current registration with `codex mcp list`, then verify the handshake with `./test.sh --aseprite`. If the Pixel Art XL registration is missing, add it with `codex mcp add pixel-art-xl --url http://127.0.0.1:8766/mcp`. If the Aseprite registration is missing, add it with `codex mcp add aseprite --url http://127.0.0.1:8765/mcp`. A running Codex session discovers updated registrations after restart.

Use Pixel Art XL for initial artwork and generative changes. For a character or creature, call `pixel-art-xl.generate_artistic_sprite` in natural language and let it choose `diagnostic-benchmark-128`, 128×128, Euler, 40 steps, CFG 5.5 and LoRA 1.1. Choose nearest or PixelOE only when a comparison is useful. Inspect the returned validation status and use `screen_artistic_sprite` plus `view_sprite`; a failed candidate has no published final path and must not be imported as approved art.

Preserve the 128×128 source, seed and original PNG. On an accepted result, pass the PNG path to `aseprite.copy_sprite` to make a new `.aseprite` copy. Inspect with `get_sprite_info` / `view_sprite`; use Aseprite for exact pixel edits, layers and animation. Export Godot spritesheets at scale 1 to preserve 128×128 frames. Never overwrite references or reduce the source destructively for in-game display scale.
