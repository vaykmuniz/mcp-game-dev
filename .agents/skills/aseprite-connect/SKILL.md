---
name: aseprite-connect
description: Verify the native Aseprite and Pixel Art XL Streamable HTTP MCPs in Codex and use them together for pixel-art asset production.
---

# Connect the pixel art MCPs in Codex

In this WSL workspace, `aseprite` uses `http://127.0.0.1:8765/mcp` and `pixel-art-xl` uses `http://127.0.0.1:8766/mcp`. Check the current registration with `codex mcp list`, then verify the handshake with `./test.sh --aseprite`. If the Pixel Art XL registration is missing, add it with `codex mcp add pixel-art-xl --url http://127.0.0.1:8766/mcp`. If the Aseprite registration is missing, add it with `codex mcp add aseprite --url http://127.0.0.1:8765/mcp`. A running Codex session discovers updated registrations after restart.

Use Pixel Art XL for the initial artwork and generative changes. Generate alternatives with the project's profile, inspect them with `pixel-art-xl.view_sprite`, and choose by silhouette and clarity at the final resolution. Keep the original image and seed. Pass the processed PNG path, relative to `game-assets/`, to `aseprite.copy_sprite` to create the editable file. Use Aseprite for pixel changes, layers, animation, inspection, and PNG export.
