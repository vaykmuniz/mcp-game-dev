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

Use `mise run setup` and `mise run up` from the workspace root to install and start Pixel Art XL on port 8766. Use that MCP for generation and reference-guided or masked edits. Use Aseprite for exact edits and PNG / Aseprite exports. The generation service has its own lifecycle.
