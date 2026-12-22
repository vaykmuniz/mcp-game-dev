"""Direct SDXL generation. Explicit editing and styling options use the shared runtime."""
from uuid import uuid4

from .images import asset_path, save
from .runtime import SDXLRuntime, _dimensions, _pick_seeds, _suffix, _variant_name


class Engine(SDXLRuntime):
    def render(self, prompt, *, negative_prompt=None, width=None, height=None,
               seed=None, steps=None, guidance_scale=None, lora_strength=None,
               output_path=None, count=1, asset_type="sprite", **options):
        if not prompt.strip():
            raise ValueError("Describe the requested sprite or edit.")
        if options.get("sampler", "euler") != "euler" or any(
            options.get(key) for key in (
                "profile", "reference_image", "reference_images", "source", "mask_image",
                "postprocess", "diagnostic_dir", "publication_gate", "require_no_truncation",
            )
        ):
            return self._render_advanced(
                prompt, negative_prompt=negative_prompt, width=width, height=height,
                seed=seed, steps=steps, guidance_scale=guidance_scale, lora_strength=lora_strength,
                output_path=output_path, count=count, asset_type=asset_type, **options,
            )

        settings = self._hardware()
        width, height = width or 128, height or 128
        dims = _dimensions((width, height), settings.native_resolution)
        steps = 25 if steps is None else steps
        guidance = 5.5 if guidance_scale is None else guidance_scale
        lora = 1.0 if lora_strength is None else lora_strength
        negative = negative_prompt or ""
        targets = []
        for index in range(1, count + 1):
            name = _variant_name(output_path, index) if count > 1 else output_path
            name = name or f"outputs/generation-{uuid4().hex}.png"
            original = _suffix(name, ".original")
            if asset_path(name).suffix.lower() != ".png" or asset_path(name).exists() or asset_path(original).exists():
                raise ValueError(f"Choose an unused PNG filename and .original.png sibling: {name}")
            targets.append(original)

        results = []
        with self.lock:
            for chosen_seed, target in zip(_pick_seeds(seed, [], count), targets):
                image, seconds, peak, reserved, tokens = self._infer(
                    prompt, negative, dims, chosen_seed, steps, guidance, lora, "euler",
                    init=None, mask=None, strength=1.0, references=[], reference_strength=0.0,
                )
                path = save(image, target, "original")
                results.append({
                    "path": path, "original_path": path, "seed": chosen_seed,
                    "width": image.width, "height": image.height,
                    "native_width": image.width, "native_height": image.height,
                    "requested_width": width, "requested_height": height,
                    "prompt": prompt, "negative_prompt": negative, "sampler": "euler",
                    "steps": steps, "guidance_scale": guidance, "lora_strength": lora,
                    "asset_type": asset_type, "postprocessed": False, "device": settings.device,
                    "seconds": seconds, "peak_vram_bytes": peak, "peak_reserved_vram_bytes": reserved,
                    "tokenization": tokens, "references": [], "reference_strength": None,
                    "source": None, "strength": None, "grid": None, "validation": None,
                    "diagnostic_dir": None, "candidate_artifacts": None, "reduction_method": None,
                })
        return results
