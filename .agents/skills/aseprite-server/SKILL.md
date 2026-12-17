---
name: aseprite-server
description: Check or start the native WSL Aseprite MCP for precise editing and use the separate Pixel Art XL MCP for generative pixel art.
---

# Native Aseprite MCP server

Use `./test.sh --aseprite` from the workspace root to verify both MCPs. The existing native Aseprite MCP listens on loopback port 8765 and reads its licensed Aseprite Steam executable path from `aseprite-mcp/.env`.

When the Aseprite port is idle and the user asks to start the service, use its own environment from the workspace root:

```bash
cd aseprite-mcp
ASEPRITE_MCP_ASSET_DIR="$PWD/../game-assets" ASEPRITE_MCP_HOST=127.0.0.1 \
  MCP_TRANSPORT=streamable-http .venv/bin/python -m aseprite_mcp
```

Use `mise run setup:aseprite` to install the Aseprite MCP environment and `mise run setup:pixel-art-xl` to install Pixel Art XL. For the experimental 128×128 artistic workflow on the 4 GiB GPU, start Pixel Art XL with `PIXEL_ART_XL_DEVICE=cuda PIXEL_ART_XL_OFFLOAD=sequential PIXEL_ART_XL_NATIVE_RESOLUTION=1024 mise run start:pixel-art-xl`; this enables VAE tiling through the sequential-offload path. If that still OOMs, retry with `PIXEL_ART_XL_ATTENTION_SLICING=1` before lowering resolution. Confirm the active profile tools with `.pixel-workspace/pixel-art-xl-venv/bin/python -m pipelines.check` and `get_model_info`. Use Aseprite for exact edits, inspection and scale-1 Godot spritesheet exports. The generation service has its own lifecycle; before restarting, verify the PID belongs to this workspace and do not stop a service owned by another agent.
