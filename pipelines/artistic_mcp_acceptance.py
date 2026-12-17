"""Sequential end-to-end checks through the Pixel Art XL and Aseprite MCPs."""
import argparse
import asyncio
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from pipelines.check import session_at
from pipelines.validate import call
from pixel_art_xl.images import asset_path, read_image


SUBJECTS = [
    ("clockwork-ranger", 867301, "Clockwork ranger, broad copper hat, teal scarf, compact crossbow lowered at side, sturdy boots, copper and teal palette."),
    ("moon-moth-creature", 867302, "Moon-moth creature, crescent wings, small mask face, short legs, indigo and pale gold."),
    ("moss-troll", 867303, "Stone troll, broad hunched shape, moss covering, clear two arms and two legs, gray and green."),
]
NEGATIVE = "multiple characters, duplicate, group, sprite sheet, multiple poses, scenery, environment, ground shadow, cropped, cut off, touching canvas edge, text, watermark"


async def run(out):
    directory = asset_path(out)
    directory.mkdir(parents=True, exist_ok=False)
    records = []
    async with session_at(8766, timeout=1800) as (session, init):
        tools = {item.name for item in (await session.list_tools()).tools}
        required = {"generate_artistic_sprite", "list_generation_profiles", "get_model_info",
                    "screen_artistic_sprite", "view_sprite"}
        missing = required - tools
        if missing:
            raise RuntimeError(f"MCP sem a implementação atualizada: ferramentas ausentes {sorted(missing)}")
        info = await call(session, "get_model_info")
        if info.get("device") != "cuda" or info.get("native_resolution") != 1024:
            raise RuntimeError(f"Esperava CUDA e native 1024; detectado {info.get('device')} / {info.get('native_resolution')}")
        if info.get("offload") != "sequential" or not info.get("vae_tiling"):
            raise RuntimeError(f"Esperava offload sequencial e VAE tiling; recebido {info.get('offload')} / {info.get('vae_tiling')}")
        expected_revision = "8bf4a4d9ea283e00a51fafda8e0539f8248ea037"
        if info.get("model_revisions", {}).get("nerijs/pixel-art-xl") != expected_revision:
            raise RuntimeError("A revisão local do Pixel Art XL não corresponde ao benchmark.")
        profiles = await call(session, "list_generation_profiles")
        if profiles["recommended_for_characters_and_creatures"] != "diagnostic-benchmark-128":
            raise RuntimeError("Perfil artístico recomendado incorreto.")
        for name, seed, prompt in SUBJECTS:
            args = {
                "prompt": prompt, "negative_prompt": NEGATIVE, "profile": "diagnostic-benchmark-128",
                "seed": seed, "width": 128, "height": 128, "steps": 40,
                "guidance_scale": 5.5, "lora_strength": 1.1, "sampler": "euler",
                "reduction_method": "nearest", "output_path": f"{out}/{name}.png",
            }
            result = await call(session, "generate_artistic_sprite", args)
            tokenization = result.get("tokenization")
            if not tokenization or tokenization.get("truncated"):
                raise RuntimeError(f"Tokenização ausente ou truncada para {name}: {tokenization}")
            path = result.get("path") or (result.get("candidate_artifacts") or {}).get("processed")
            if not path:
                raise RuntimeError(f"Geração {name} não retornou artefato revisável: {result}")
            screen = await call(session, "screen_artistic_sprite", {"source": path, "width": 128, "height": 128})
            preview = await session.call_tool("view_sprite", {"source": path, "scale": 4})
            if preview.isError or not any(block.type == "image" and block.mimeType == "image/png" for block in preview.content):
                raise RuntimeError(f"view_sprite MCP falhou para {name}")
            result["screen_tool_result"] = screen
            records.append({"name": name, "result": result, "screen": screen, "tool_preview": True})
            print(f"{name}: {result['publication_status']} | seed={seed} | {result['device']} | {result['native_width']}×{result['native_height']} -> {result['width']}×{result['height']}", flush=True)

    # Nearest-neighbor gallery for visual review; never resize the PNG assets themselves.
    cells = []
    for record in records:
        image_path = record["result"].get("path") or record["result"]["candidate_artifacts"]["processed"]
        image = read_image(image_path)
        if image.size != (128, 128):
            raise RuntimeError(f"{image_path} não manteve 128×128: {image.size}")
        cells.append((record["name"], image))
    gallery = Image.new("RGB", (len(cells) * 544, 600), "#33343a")
    draw = ImageDraw.Draw(gallery)
    for index, (name, sprite) in enumerate(cells):
        x = index * 544
        draw.text((x + 8, 8), name, fill="white")
        checker = Image.new("RGBA", (512, 512), "#ddd9d0")
        tile = ImageDraw.Draw(checker)
        for y in range(0, 512, 32):
            for xx in range(0, 512, 32):
                if (xx // 32 + y // 32) % 2:
                    tile.rectangle((xx, y, xx+31, y+31), fill="#bdb9b2")
        checker.alpha_composite(sprite.resize((512, 512), Image.Resampling.NEAREST))
        gallery.paste(checker.convert("RGB"), (x + 8, 36))
    gallery.save(directory / "gallery-nearest-4x.png")

    # Aseprite is exercised through its real MCP endpoint on the first reviewable output.
    reviewable = next((r for r in records if r["result"].get("path") or r["result"].get("candidate_artifacts")), None)
    aseprite = {"status": "skipped", "reason": "nenhum resultado produziu PNG revisável"}
    if reviewable:
        source = reviewable["result"].get("path") or reviewable["result"]["candidate_artifacts"]["processed"]
        stem = Path(source).stem
        source_abs = str(asset_path(source))
        ase_path = str(asset_path(f"{out}/{stem}.aseprite"))
        export_path = str(asset_path(f"{out}/{stem}-aseprite-export.png"))
        sheet_path = str(asset_path(f"{out}/{stem}-godot-sheet.png"))
        sheet_data_path = str(asset_path(f"{out}/{stem}-godot-sheet.json"))
        edit_path = str(asset_path(f"{out}/{stem}-edit-test.aseprite"))
        edit_export_path = f"{out}/{stem}-edit-test.png"
        source_pixels = np.asarray(read_image(source)).copy()
        ys, xs = np.nonzero(source_pixels[..., 3] == 255)
        edit_x, edit_y = int(xs[len(xs)//2]), int(ys[len(ys)//2])
        edit_color = np.array([255, 0, 255, 255], dtype=np.uint8)
        async with session_at(8765, timeout=180) as (editor, _):
            copied = await call(editor, "copy_sprite", {"filename": source_abs, "output_filename": ase_path, "overwrite": False})
            if "Sprite copied" not in str(copied):
                raise RuntimeError(f"Aseprite MCP não criou o arquivo editável: {copied}")
            info_text = await call(editor, "get_sprite_info", {"filename": ase_path})
            if isinstance(info_text, dict) and "result" in info_text:
                info_text = info_text["result"]
            info_value = json.loads(info_text) if isinstance(info_text, str) else info_text
            if info_value.get("width") != 128 or info_value.get("height") != 128:
                raise RuntimeError(f"Aseprite alterou dimensões: {info_value}")
            preview = await editor.call_tool("view_sprite", {"filename": ase_path, "scale": 4})
            if preview.isError or not any(block.type == "image" for block in preview.content):
                raise RuntimeError("Preview Aseprite MCP falhou")
            edited_copy = await call(editor, "copy_sprite", {
                "filename": ase_path, "output_filename": edit_path, "overwrite": False,
            })
            if "Sprite copied" not in str(edited_copy):
                raise RuntimeError(f"Aseprite MCP não criou a cópia de edição: {edited_copy}")
            await call(editor, "draw_pixels", {"filename": edit_path,
                        "pixels": [{"x": edit_x, "y": edit_y, "color": "#ff00ff"}]})
            edit_preview = await editor.call_tool("view_sprite", {"filename": edit_path, "frames": "1", "scale": 4})
            if edit_preview.isError or not any(block.type == "image" for block in edit_preview.content):
                raise RuntimeError("Preview da edição MCP Aseprite falhou")
            await call(editor, "export_sprite", {"filename": edit_path, "output_filename": edit_export_path, "format": "png"})
            exported = await call(editor, "export_sprite", {"filename": ase_path, "output_filename": export_path, "format": "png"})
            sheet_result = await call(editor, "export_spritesheet", {"filename": ase_path, "output_filename": sheet_path,
                        "sheet_type": "horizontal", "scale": 1, "padding": 0, "data_filename": sheet_data_path})
            if "successfully" not in str(exported) or "exported" not in str(sheet_result):
                raise RuntimeError(f"Aseprite export MCP falhou: {exported}; {sheet_result}")
        if not asset_path(f"{out}/{stem}.aseprite").is_file() or not asset_path(f"{out}/{stem}-godot-sheet.png").is_file():
            raise RuntimeError("Aseprite MCP informou sucesso mas não escreveu os artefatos")
        if not np.array_equal(np.asarray(read_image(source)), np.asarray(read_image(f"{out}/{stem}-aseprite-export.png"))):
            raise RuntimeError("Round trip Aseprite alterou pixels RGBA ou dimensões")
        if not np.array_equal(np.asarray(read_image(source)), np.asarray(read_image(f"{out}/{stem}-godot-sheet.png"))):
            raise RuntimeError("Spritesheet scale 1 alterou pixels, transparência ou dimensões")
        expected_edit = source_pixels.copy()
        expected_edit[edit_y, edit_x] = edit_color
        if not np.array_equal(expected_edit, np.asarray(read_image(edit_export_path))):
            raise RuntimeError("Aseprite MCP não preservou a edição pontual ou alterou pixels extras")
        aseprite = {"status": "passed", "editable": f"{out}/{stem}.aseprite", "png_export": f"{out}/{stem}-aseprite-export.png",
                    "godot_spritesheet": f"{out}/{stem}-godot-sheet.png", "dimensions_preserved": True, "pixels_preserved": True,
                    "edit_copy": f"{out}/{stem}-edit-test.aseprite", "edited_png": edit_export_path,
                    "one_pixel_edit": {"x": edit_x, "y": edit_y, "color": "#ff00ff"},
                    "source_publication_status": reviewable["result"]["publication_status"]}

    report = {"server": {"protocol": init.protocolVersion, "name": init.serverInfo.name,
                          "device": info["device"], "gpu": info["gpu"], "native_resolution": info["native_resolution"],
                          "offload": info["offload"], "model_revisions": info["model_revisions"]},
              "profile": "diagnostic-benchmark-128", "generation_defaults": {"width": 128, "height": 128,
              "sampler": "euler", "steps": 40, "guidance_scale": 5.5, "lora_strength": 1.1},
              "records": records, "aseprite": aseprite,
              "note": "Automated composition checks are conservative screens; human visual approval remains required."}
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(directory / "gallery-nearest-4x.png", flush=True)
    print(directory / "report.json", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="outputs/diagnostics/artistic-mcp-e2e")
    args = parser.parse_args()
    if not args.out.startswith("outputs/"):
        parser.error("--out must remain below outputs/")
    asyncio.run(run(args.out))


if __name__ == "__main__":
    main()
