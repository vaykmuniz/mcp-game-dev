"""Check the real HTTP transport and expected MCP tool schemas."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

PIXEL_TOOLS = {
    "generate_sprite", "generate_variations", "edit_sprite", "edit_sprite_region",
    "generate_artistic_sprite", "list_generation_profiles", "screen_artistic_sprite",
    "generate_from_reference", "normalize_pixel_grid", "apply_palette", "remove_background",
    "view_sprite", "get_model_info",
    "analyze_sprite_collection", "extract_sprite_palette", "find_sprite_references",
    "generate_sprite_from_reference", "generate_sprite_variations", "generate_style_consistent_sprite",
    "pixel_perfect_downscale", "apply_sprite_palette", "validate_sprite", "compare_sprite_variations",
}
AUDIO_TOOLS = {"generate_audio", "check_audio"}
ASEPRITE_TOOLS = {"copy_sprite", "view_sprite", "export_sprite"}


@asynccontextmanager
async def session_at(port, timeout=1800):
    async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as streams:
        async with ClientSession(*streams[:2], read_timeout_seconds=timedelta(seconds=timeout)) as session:
            initialization = await session.initialize()
            yield session, initialization


async def probe(port, expected):
    async with session_at(port) as (session, initialization):
        tools = await session.list_tools()
        missing = expected - {tool.name for tool in tools.tools}
        if missing:
            raise RuntimeError(f"Ferramentas ausentes {sorted(missing)}")
        print(f"{initialization.serverInfo.name}: MCP {initialization.protocolVersion}, "
              f"{len(tools.tools)} ferramentas")


async def check(port, expected, attempts):
    for index in range(attempts):
        try:
            await asyncio.wait_for(probe(port, expected), timeout=3)
            return
        except Exception as exc:
            if index == attempts - 1:
                raise RuntimeError(
                    f"Não foi possível verificar o MCP em 127.0.0.1:{port} após {attempts} tentativa(s): {exc}"
                ) from exc
            await asyncio.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    services = parser.add_mutually_exclusive_group()
    services.add_argument("--aseprite", action="store_true")
    services.add_argument("--aseprite-only", action="store_true")
    services.add_argument("--audio-only", action="store_true")
    parser.add_argument("--attempts", type=int, default=1)
    args = parser.parse_args()
    if args.audio_only:
        asyncio.run(check(8767, AUDIO_TOOLS, args.attempts))
        return
    if not args.aseprite_only:
        asyncio.run(check(8766, PIXEL_TOOLS, args.attempts))
    if args.aseprite or args.aseprite_only:
        asyncio.run(check(8765, ASEPRITE_TOOLS, args.attempts))


if __name__ == "__main__":
    main()
