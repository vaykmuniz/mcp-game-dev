"""Compatibility entry point for the old dual-server status check."""
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipelines.check import PIXEL_TOOLS, check


async def main(attempts):
    await check(8766, PIXEL_TOOLS, attempts)
    await check(8765, {"copy_sprite"}, attempts)


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 1))
