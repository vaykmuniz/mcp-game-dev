"""PixelOE RGB reduction with the same alpha sampling as Nearest Neighbor."""
import numpy as np
from PIL import Image


def pixelize_rgba(image: Image.Image, width: int, height: int, thickness: int = 3) -> Image.Image:
    import torch
    from pixeloe.torch.pixelize import pixelize

    image = image.convert("RGBA")
    alpha = image.getchannel("A").resize((width, height), Image.Resampling.NEAREST)
    matte = Image.new("RGBA", image.size, "white")
    matte.alpha_composite(image)
    pixel_size = 16
    rgb = matte.convert("RGB").resize((width * pixel_size, height * pixel_size), Image.Resampling.LANCZOS)
    tensor = torch.from_numpy(np.array(rgb)).permute(2, 0, 1).unsqueeze(0).float() / 255
    with torch.inference_mode():
        reduced = pixelize(
            tensor, pixel_size=pixel_size, thickness=thickness, mode="contrast", backend="torch",
            do_quant=False, do_color_match=False, no_post_upscale=True,
        )
    array = reduced[0].permute(1, 2, 0).clamp(0, 1).mul(255).round().byte().numpy()
    result = Image.fromarray(array)
    result.putalpha(alpha)
    return result
