"""Local Streamable HTTP MCP backed by the workspace's audio Mise actions."""
import asyncio
import json
import os
from pathlib import Path
import signal
from typing import Annotated, Literal

from fastmcp import FastMCP
from pydantic import Field

from .weights import ROOT
from .engine import MUSIC, SFX

mcp = FastMCP("stable-audio")
generation_slot = asyncio.Lock()


async def action(task, *args):
    process = await asyncio.create_subprocess_exec(
        "bash", str(ROOT / "orchestration/audio.sh"), task, *args,
        cwd=ROOT, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = await process.communicate()
    except asyncio.CancelledError:
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            await process.wait()
        raise
    if process.returncode:
        raise RuntimeError(stderr.decode(errors="replace").strip() or f"{task} falhou.")
    return stdout.decode().strip()


@mcp.tool
async def generate_audio(
    prompt: Annotated[str, Field(min_length=1)],
    seed: Annotated[int, Field(ge=0, lt=2**53)] = 0,
    duration: Annotated[float, Field(ge=0.25, le=11)] = 2,
    variations: Annotated[int, Field(ge=1, le=16)] = 1,
    output_dir: str = "outputs/audio",
    preset: str = "impact",
    kind: Literal["sfx", "music"] = "sfx",
    bpm: Annotated[int, Field(ge=60, le=180)] = 120,
    bars: Annotated[int, Field(ge=1, le=16)] = 4,
) -> dict:
    """Generate procedural 16-bit game SFX or music. Prompt names the event or mood."""
    target = (ROOT / Path(output_dir)).resolve()
    output_root = (ROOT / "outputs").resolve()
    if not target.is_relative_to(output_root):
        raise ValueError("Use um diretório em outputs/ para salvar a geração pelo MCP.")
    async with generation_slot:
        if (kind == "sfx" and preset not in SFX) or (kind == "music" and preset not in MUSIC):
            raise ValueError(f"Preset inválido para {kind}.")
        result = await action("generate", f"--kind={kind}", f"--seed={seed}",
            f"--duration={duration}", f"--variations={variations}", f"--output-dir={target}",
            f"--preset={preset}", f"--bpm={bpm}", f"--bars={bars}")
    return json.loads(result)


@mcp.tool
async def check_audio() -> dict:
    """Check the offline model files and export formats through Mise."""
    return {"ready": True, "message": await action("check")}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8767, path="/mcp",
            json_response=True, stateless_http=True)
