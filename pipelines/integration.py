"""Exercise editing, SDXL reference conditioning, and an Aseprite round trip on generated art."""
import argparse
import asyncio
import json

import numpy as np
from PIL import Image, ImageDraw

from pipelines.check import session_at
from pipelines.validate import call
from pixel_art_xl.images import asset_path, read_image, save


def image_block(result):
    assert any(block.type == "image" and block.mimeType == "image/png" for block in result)


async def run(source, out, aseprite_only):
    def file(name):
        return f"{out}/{name}"

    sprite = read_image(source)
    rgba = np.asarray(sprite)
    records = {}
    directory = asset_path(out)
    directory.mkdir(parents=True, exist_ok=True)
    async with session_at(8765) as (editor, _):
        copied = file("warrior.aseprite")
        exported = file("warrior-export.png")
        # Aseprite treats sibling numbered PNGs as frames. Stage one candidate with a plain name.
        input_png = save(sprite, file("source.png"), "source")
        await call(editor, "copy_sprite", {"filename": input_png, "output_filename": copied})
        assert asset_path(copied).is_file()
        image_block(await call(editor, "view_sprite", {"filename": copied}))
        await call(editor, "export_sprite", {"filename": copied, "output_filename": exported})
        assert np.array_equal(np.asarray(read_image(exported)), rgba), "Aseprite changed the original pixels"
        records.update(aseprite=copied, png_export=exported, aseprite_rgba_exact=True)
        print("Aseprite: importação, preview MCP e exportação com RGBA idêntico", flush=True)
        # Verify a real one-pixel Aseprite edit and export the edited asset as a second PNG.
        highlight = np.array([255, 224, 153, 255], dtype=np.uint8)
        pixels = np.argwhere((rgba[..., 3] == 255) & (rgba[..., 0] > 180) &
                             (rgba[..., 1] < 190) & (rgba[..., 2] < 90))
        if len(pixels):
            y, x = map(int, pixels[len(pixels) // 4])
            await call(editor, "draw_pixels", {
                "filename": copied, "pixels": [{"x": x, "y": y, "color": "#ffe099"}],
            })
            image_block(await call(editor, "view_sprite", {"filename": copied, "frames": "1"}))
            edited = file("warrior-final.png")
            await call(editor, "export_sprite", {"filename": copied, "output_filename": edited})
            expected = rgba.copy()
            expected[y, x] = highlight
            assert np.array_equal(np.asarray(read_image(edited)), expected)
            records.update(aseprite_final_png=edited, exact_pixel_edit={"x": x, "y": y})
            print("Aseprite: retoque de um pixel conferido no PNG final", flush=True)
    if aseprite_only:
        (directory / "integration.json").write_text(json.dumps(records, indent=2) + "\n")
        return
    mask = Image.new("L", sprite.size)
    x0, y0, x1, y1 = sprite.getchannel("A").getbbox()
    ImageDraw.Draw(mask).rectangle((x0, y0, x1 - 1, y0 + max(4, (y1 - y0) // 4)), fill=255)
    mask_path = save(mask, file("mask.png"), "mask")
    selected = np.asarray(mask) > 0
    async with session_at(8766) as (session, _):
        for fmt, contents in {
            "hex": "#171322\n#ED803B\n#FFB658\n",
            "gpl": "GIMP Palette\nName: Validation\nColumns: 3\n#\n23 19 34 Dark\n237 128 59 Orange\n255 182 88 Light\n",
        }.items():
            palette_path = file("test." + fmt)
            with asset_path(palette_path).open("x") as palette_file:
                palette_file.write(contents)
            result = await call(session, "apply_palette", {
                "source": source, "palette": palette_path, "output_path": file(f"palette-{fmt}.png"),
            })
            colors = {tuple(pixel) for pixel in np.asarray(read_image(result["path"])).reshape(-1, 4)}
            assert colors <= {(0, 0, 0, 0), (23, 19, 34, 255), (237, 128, 59, 255), (255, 182, 88, 255)}
        await call(session, "normalize_pixel_grid", {
            "source": source, "width": 48, "height": 48, "output_path": file("grid-48.png"),
        })
        await call(session, "remove_background", {
            "source": source, "output_path": file("alpha.png"),
        })
        common = {"profile": "medieval", "sampler": "lcm", "steps": 5}
        records["img2img"] = await call(session, "edit_sprite", {
            **common, "sampler": "euler", "source": source, "strength": 0.6,
            "prompt": "orange knight with a burgundy cape, preserve the armor",
            "output_path": file("img2img.png"),
        })
        assert not np.array_equal(np.asarray(read_image(records["img2img"]["path"])), rgba)
        print("Img2img: sprite alterado pelo SDXL", flush=True)
        records["inpaint"] = await call(session, "edit_sprite_region", {
            **common, "source": source, "mask_image": mask_path, "prompt": "orange knight with dark violet helmet",
            "strength": 0.8, "output_path": file("inpaint.png"),
        })
        changed = np.asarray(read_image(records["inpaint"]["path"]))
        assert np.array_equal(changed[~selected], rgba[~selected]), "RGBA changed outside the mask"
        changed_count = int((changed[selected] != rgba[selected]).any(axis=-1).sum())
        assert changed_count > 0, "Region remained unchanged"
        records["inpaint_changed_pixels"] = changed_count
        records["inpaint_outside_mask_exact"] = True
        print(f"Inpainting: {changed_count} pixels alterados dentro da máscara e zero fora", flush=True)
        records["reference"] = await call(session, "generate_from_reference", {
            **common, "reference_image": source, "prompt": "full-body guard in purple armor with a steel sword, upright pose",
            "output_path": file("reference.png"), "reference_strength": 0.48,
        })
        assert "h94/IP-Adapter" in (await call(session, "get_model_info"))["loaded_models"]
        image_block(await call(session, "view_sprite", {"source": records["reference"]["path"], "scale": 2}))
        print("IP-Adapter: imagem condicionada e retornada como conteúdo visual MCP", flush=True)
        records["variations"] = await call(session, "generate_variations", {
            **common, "count": 2, "prompt": "one green potion bottle on white", "seed": 101, "steps": 3,
            "output_path": file("variation.png"), "width": 16, "height": 16,
        })
        variations = records["variations"]["variations"]
        assert [item["seed"] for item in variations] == [101, 102]
        assert not np.array_equal(np.asarray(read_image(variations[0]["path"])),
                                  np.asarray(read_image(variations[1]["path"])))
        print("Variações: duas seeds e dois sprites distintos após carregamento do IP-Adapter", flush=True)
    (directory / "integration.json").write_text(json.dumps(records, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="outputs/validation/guerreiro-1.png")
    parser.add_argument("--out", default="outputs/integration")
    parser.add_argument("--aseprite-only", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.source, args.out, args.aseprite_only))


if __name__ == "__main__":
    main()
