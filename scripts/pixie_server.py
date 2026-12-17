"""Local MCP adapter for Pixie's published inference code."""

if __name__ == "__main__":
    raise SystemExit("O servidor Pixie foi desativado. Use ./install.sh e ./start.sh para Pixel Art XL.")

import asyncio
import os
import secrets
import sys
from functools import cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

import torch
from mcp.server.fastmcp import FastMCP
from PIL import Image
from pydantic import Field
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / ".pixel-workspace" / "weights"
ASSETS = ROOT / "exemples" / "game-assets"
sys.path.insert(0, str(ROOT / "pixie"))

from train.sample_pixie import empty_text, encode, load_clip, load_model, to_rgba

mcp = FastMCP("pixie", host="127.0.0.1", port=8766, json_response=True)
generation_lock = asyncio.Lock()


@cache
def text_encoder():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        torch.set_num_threads(int(os.environ.get("PIXIE_CPU_THREADS", "4")))
    clip_dir = WEIGHTS / "clip"
    return (device, load_clip(clip_dir / "model.safetensors", device),
            Tokenizer.from_file(str(clip_dir / "tokenizer.json")))


@cache
def sprite_model(size: int, device: torch.device):
    return load_model(WEIGHTS / f"pixie-{size}", device)


@torch.inference_mode()
def render(prompt: str, size: int, seed: int) -> dict[str, str | int]:
    device, clip, tokenizer = text_encoder()
    model, palette, side = sprite_model(size, device)
    ids, _ = encode(tokenizer, prompt)
    text = torch.tensor(ids.astype("int64"), device=device).unsqueeze(0)
    generator = torch.Generator(device=device).manual_seed(seed)
    pixels = model.sample(
        clip(text), clip(empty_text(1, device)), cfg=2.0,
        temperature=0.8, top_k=32, generator=generator,
    )
    sprite = Image.fromarray(to_rgba(pixels.cpu().numpy().reshape(side, side), palette))
    relative = Path("generated") / f"pixie-{side}-{uuid4().hex}.png"
    target = ASSETS / relative
    target.parent.mkdir(exist_ok=True)
    with target.open("xb") as output:
        sprite.save(output, format="PNG")
    return {"path": relative.as_posix(), "width": side, "height": side, "seed": seed}


@mcp.tool()
async def generate_sprite(
    prompt: str,
    size: Literal[16, 32] = 32,
    seed: Annotated[int, Field(ge=0, le=2**53 - 1)] | None = None,
) -> dict[str, str | int]:
    """Generate one transparent pixel-art sprite. The returned path is also usable by Aseprite."""
    if not prompt.strip():
        raise ValueError("Enter a short description of the sprite.")
    selected_seed = secrets.randbits(53) if seed is None else seed
    async with generation_lock:
        return await asyncio.to_thread(render, prompt.strip(), size, selected_seed)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
