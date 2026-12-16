import os

from . import mcp
from .tools import *

if __name__ == "__main__":
    asset_dir = os.getenv("ASEPRITE_MCP_ASSET_DIR")
    if asset_dir:
        os.chdir(asset_dir)
    transport = os.getenv("MCP_TRANSPORT", "stdio").strip().lower()
    if transport == "stdio":
        mcp.run(transport="stdio")
    elif transport in {"http", "streamable-http", "streamable_http"}:
        mcp.settings.host = os.getenv("ASEPRITE_MCP_HOST", "127.0.0.1")
        mcp.settings.port = 8765
        mcp.settings.streamable_http_path = "/mcp"

        mcp.run(transport="streamable-http")
    else:
        raise ValueError(
            f"Unsupported MCP_TRANSPORT={transport!r}; use 'stdio' or 'streamable-http'."
        )
