"""A resident SDXL model with shared generation, img2img, and inpaint components."""
from dataclasses import asdict, dataclass
import logging
import os
from pathlib import Path
import secrets
import threading
from time import perf_counter
from uuid import uuid4

import psutil
from PIL import Image, ImageOps

from scripts.gpu import acquire_gpu

from .images import asset_path, read_image, save
from .profiles import Profile, load_profile
from .weights import BASE, ENCODER, IP, IP_FILE, LCM, LCM_FILE, PIXEL, PIXEL_FILE, VAE, VAE_FILE, VARIANT, model_path

GIB = 2**30
LOG = logging.getLogger("pixel-art-xl")


@dataclass(frozen=True)
class Settings:
    device: str
    gpu: str | None
    vram_bytes: int | None
    cuda_version: str | None
    ram_bytes: int
    dtype: str
    offload: str
    native_resolution: int
    cpu_threads: int


def detect():
    import torch

    device = os.getenv("PIXEL_ART_XL_DEVICE", "auto")
    if device not in {"auto", "cuda", "cpu"}:
        raise ValueError("PIXEL_ART_XL_DEVICE must be auto, cuda or cpu.")
    cuda = device != "cpu" and torch.cuda.is_available()
    if device == "cuda" and not cuda:
        raise RuntimeError("CUDA requested but unavailable. Check /dev/dxg and the PyTorch build.")
    memory = torch.cuda.mem_get_info() if cuda else None
    free, total = memory or (0, 0)
    ram = psutil.virtual_memory().total
    dtype = "float16" if cuda else "float32"
    # Small WSL guests cannot fit full FP32 SDXL in RAM. FP16 runs on modern PyTorch CPUs,
    # though it does not offer CUDA throughput, and attention is bounded by a smaller canvas.
    if not cuda and ram < 16 * GIB:
        dtype = "float16"
    default = "none" if not cuda or free >= 12 * GIB else "model" if free >= 7 * GIB else "sequential"
    offload = os.getenv("PIXEL_ART_XL_OFFLOAD", "auto")
    offload = default if offload == "auto" else offload
    if offload not in {"none", "model", "sequential"} or (not cuda and offload != "none"):
        raise ValueError("Offload must be auto, none, model or sequential. CUDA is required for offload.")
    resolution = int(os.getenv("PIXEL_ART_XL_NATIVE_RESOLUTION", "0") or "0")
    resolution = resolution or (1024 if cuda and total >= 8 * GIB else 768 if cuda else 512)
    if resolution not in {512, 640, 768, 896, 1024}:
        raise ValueError("Native resolution must be 512, 640, 768, 896 or 1024.")
    threads = int(os.getenv("PIXEL_ART_XL_CPU_THREADS", "4"))
    if threads < 1:
        raise ValueError("CPU threads must be positive.")
    return Settings(
        device="cuda" if cuda else "cpu", gpu=torch.cuda.get_device_name() if cuda else None,
        vram_bytes=total if cuda else None, cuda_version=torch.version.cuda,
        ram_bytes=ram, dtype=dtype, offload=offload, native_resolution=resolution, cpu_threads=threads,
    )


class SDXLRuntime:
    def __init__(self):
        self.lock = threading.RLock()
        self.settings = None
        self.gpu_lease = None
        self.base = self.img2img = self.inpaint = None
        self.reference_loaded = False
        self.neutral_embeds = None
        self.scheduler_config = None

    def _hardware(self):
        if self.settings is None:
            self.settings = detect()
        return self.settings

    def _configure_device(self):
        settings = self._hardware()
        if settings.offload == "sequential":
            # Sequential hooks work across shared components and support each SDXL task.
            self.base.enable_sequential_cpu_offload()
        elif settings.offload == "model":
            # Model hooks depend on task-specific execution order. Install before each task.
            return
        else:
            self.base.to(settings.device)

    def _make_wrappers(self):
        from diffusers import AutoPipelineForImage2Image, AutoPipelineForInpainting

        self.img2img = AutoPipelineForImage2Image.from_pipe(self.base)
        self.inpaint = AutoPipelineForInpainting.from_pipe(self.base)

    def _load(self, sampler, use_reference):
        import torch
        from diffusers import AutoencoderKL, StableDiffusionXLPipeline

        # Rebuild only when switching adapters. IP-Adapter modifies the UNet.
        if self.base is not None:
            if self.sampler == sampler and self.reference_loaded == use_reference:
                return
            import gc
            self.base.remove_all_hooks()
            self.base = self.img2img = self.inpaint = None
            self.reference_loaded = False
            self.neutral_embeds = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        self.sampler = sampler
        settings = self._hardware()
        torch.set_num_threads(settings.cpu_threads)
        if settings.device == "cpu":
            LOG.warning("CUDA unavailable or CPU selected. SDXL inference can take several minutes per sprite.")
        requirements = [(BASE, "model_index.json"), (PIXEL, PIXEL_FILE), (VAE, VAE_FILE)]
        if sampler == "lcm":
            requirements.append((LCM, LCM_FILE))
        missing = [repo for repo, file in requirements if not (model_path(repo) / file).exists()]
        if missing:
            raise RuntimeError(f"Missing model weights for {', '.join(missing)}. Run ./install.sh.")
        if settings.device == "cuda" and self.gpu_lease is None:
            self.gpu_lease = acquire_gpu(wait=True)
        # CPU float16 SDXL is unsupported on common PyTorch builds. Keep the
        # production detector unchanged; diagnostics may explicitly request FP32.
        dtype_name = "float32" if settings.device == "cpu" and os.getenv("PIXEL_ART_XL_CPU_FP32") == "1" else settings.dtype
        dtype = getattr(torch, dtype_name)
        vae = AutoencoderKL.from_pretrained(
            model_path(VAE), torch_dtype=dtype, use_safetensors=True, local_files_only=True,
        )
        base = StableDiffusionXLPipeline.from_pretrained(
            model_path(BASE), variant=VARIANT, vae=vae, torch_dtype=dtype,
            use_safetensors=True, local_files_only=True, add_watermarker=False,
        )
        base.load_lora_weights(model_path(PIXEL), weight_name=PIXEL_FILE, adapter_name="pixel")
        if sampler == "lcm":
            base.load_lora_weights(model_path(LCM), weight_name=LCM_FILE, adapter_name="lcm")
        if settings.offload != "none":
            base.enable_vae_tiling()
        if os.getenv("PIXEL_ART_XL_ATTENTION_SLICING", "0").lower() in {"1", "true", "yes"}:
            base.enable_attention_slicing("max")
        self.scheduler_config = base.scheduler.config
        self.base = base
        try:
            self._configure_device()
        except Exception:
            self.base = self.img2img = self.inpaint = None
            raise

    def _reference_ready(self):
        return all((model_path(IP) / file).is_file()
                   for file in (IP_FILE, f"{ENCODER}/config.json", f"{ENCODER}/model.safetensors"))

    def _load_reference(self):
        from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection

        if self.reference_loaded:
            return
        if not self._reference_ready():
            raise RuntimeError("Install the matching SDXL IP-Adapter with ./install.sh --reference-only.")
        settings = self._hardware()
        self.base.remove_all_hooks()
        try:
            encoder = CLIPVisionModelWithProjection.from_pretrained(
                model_path(IP) / ENCODER, torch_dtype=self.base.unet.dtype,
                use_safetensors=True, local_files_only=True,
            )
            subfolder, filename = IP_FILE.rsplit("/", 1)
            self.base.load_ip_adapter(
                model_path(IP), subfolder=subfolder, weight_name=filename, image_encoder_folder=None,
            )
            self.base.register_modules(image_encoder=encoder, feature_extractor=CLIPImageProcessor())
            self._make_wrappers()
            self.reference_loaded = True
        finally:
            self._configure_device()
            if settings.offload == "model" and self.reference_loaded:
                self.base.enable_model_cpu_offload()

    def info(self):
        import torch

        settings = self._hardware()
        memory = psutil.virtual_memory()
        result = {
            **asdict(settings),
            "ram_available_bytes": memory.available,
            "process_rss_bytes": psutil.Process().memory_info().rss,
            "configured_models": [BASE, PIXEL, LCM, VAE, IP],
            "loaded_models": ([BASE, PIXEL, VAE] if self.base is not None else [])
                             + ([LCM] if self.base is not None and self.sampler == "lcm" else [])
                             + ([IP] if self.reference_loaded else []),
            "reference_weights_available": self._reference_ready(),
            "vae_tiling": settings.offload != "none",
            "attention_slicing": os.getenv("PIXEL_ART_XL_ATTENTION_SLICING", "0").lower() in {"1", "true", "yes"},
            "capabilities": {
                "text_to_image": True, "image_to_image": True, "inpaint": "SDXL base 4-channel masked latents",
                "image_reference": "SDXL IP-Adapter Plus ViT-H" if self._reference_ready() else None,
                "exact_mask_compositing": True, "cpu_fallback": "several minutes per sprite on many CPUs",
            },
        }
        if settings.device == "cuda":
            result["vram_free_bytes"], _ = torch.cuda.mem_get_info()
            result["vram_allocated_bytes"] = torch.cuda.memory_allocated()
            result["vram_reserved_bytes"] = torch.cuda.memory_reserved()
        return result

    def _reference_args(self, pipe, references, scale, guidance):
        if not self.reference_loaded:
            return {}
        pipe.set_ip_adapter_scale(scale if references else 0.0)
        if references:
            images = [ImageOps.pad(_flatten(image), (224, 224), color="white") for image in references]
            embeds = pipe.prepare_ip_adapter_image_embeds(
                [images], None, pipe._execution_device, 1, guidance > 1,
            )
            shape = embeds[0][:1, :1].shape
            self.neutral_embeds = [embeds[0].detach().cpu().new_zeros(shape)]
        elif self.neutral_embeds is not None:
            embeds = [value.repeat(2 if guidance > 1 else 1, 1, 1, 1).to(pipe._execution_device)
                      for value in self.neutral_embeds]
        else:
            # The first real reference can fail before its shape is cached. A zero-scale
            # embedding still needs the dimensions defined by the adapter's vision encoder.
            config = pipe.image_encoder.config
            import torch
            embeds = [torch.zeros(
                (2 if guidance > 1 else 1, 1, (config.image_size // config.patch_size)**2 + 1, config.hidden_size),
                dtype=pipe.unet.dtype, device=pipe._execution_device,
            )]
        return {"ip_adapter_image_embeds": embeds}

    def _infer(self, prompt, negative, dimensions, seed, steps, guidance, lora_strength,
               sampler, init, mask, strength, references, reference_strength, require_no_truncation=False):
        import torch
        from diffusers import EulerDiscreteScheduler, LCMScheduler

        self._load(sampler, bool(references))
        tokenization = _tokenization_report(self.base, prompt, negative)
        if require_no_truncation and tokenization["truncated"]:
            raise ValueError(f"Prompt exceeds an SDXL text encoder limit; exact omitted text: {tokenization['truncated_suffixes']}")
        if references:
            self._load_reference()
        if init is not None and self.img2img is None:
            self._make_wrappers()
        settings = self._hardware()
        pipe = self.inpaint if mask is not None else self.img2img if init is not None else self.base
        if settings.offload == "model":
            # Keep shared components but rebuild the offload sequence when switching pipeline.
            for wrapper in (self.base, self.img2img, self.inpaint):
                if wrapper is not None:
                    wrapper.remove_all_hooks()
            pipe.enable_model_cpu_offload()
        scheduler = LCMScheduler if sampler == "lcm" else EulerDiscreteScheduler
        pipe.scheduler = scheduler.from_config(self.scheduler_config)
        if lora_strength == 0 and sampler == "euler":
            pipe.disable_lora()
        else:
            pipe.enable_lora()
            if sampler == "lcm":
                pipe.set_adapters(["pixel", "lcm"], adapter_weights=[lora_strength, 1.0])
            else:
                pipe.set_adapters(["pixel"], adapter_weights=[lora_strength])
        args = dict(
            prompt=prompt, negative_prompt=negative, width=dimensions[0], height=dimensions[1],
            num_inference_steps=steps, guidance_scale=guidance, generator=torch.Generator().manual_seed(seed),
        )
        if init is not None:
            args.update(image=init, strength=strength)
        if mask is not None:
            args["mask_image"] = mask
        if settings.device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        start = perf_counter()
        try:
            with torch.no_grad():
                args.update(self._reference_args(pipe, references, reference_strength, guidance))
                image = pipe(**args).images[0]
        except torch.OutOfMemoryError:
            if settings.device == "cuda":
                torch.cuda.empty_cache()
            raise
        elapsed = perf_counter() - start
        peak = torch.cuda.max_memory_allocated() if settings.device == "cuda" else None
        reserved = torch.cuda.max_memory_reserved() if settings.device == "cuda" else None
        return image, round(elapsed, 2), peak, reserved, tokenization

    def _render_advanced(self, prompt, *, negative_prompt=None, width=None, height=None,
               reference_image=None, seed=None, steps=None, guidance_scale=None, lora_strength=None,
               output_path=None, profile=None, sampler="euler", transparent=None, source=None,
               mask_image=None, strength=0.5, reference_strength=None, count=1, reference_images=None,
               diagnostic_dir=None, postprocess=False, reduction_method="nearest", publication_gate=False,
               require_no_truncation=False, asset_type="sprite"):
        if not prompt.strip():
            raise ValueError("Describe the requested sprite or edit.")
        from .profiles import background_removal_enabled
        resolved_transparent = background_removal_enabled(asset_type, transparent)
        if publication_gate and not postprocess:
            raise ValueError("The publication gate applies only to an explicitly postprocessed image.")
        config = load_profile(profile) if profile else Profile(prompt="", negative_prompt="", lora_strength=1.0)
        init = read_image(source) if source else None
        mask = _mask(mask_image, init) if mask_image else None
        if mask is not None:
            width, height = init.size
        else:
            width = width if width is not None else config.width
            height = height if height is not None else config.height
        targets = [_variant_name(output_path, index) if count > 1 else output_path
                   for index in range(1, count + 1)]
        diagnostic_root = Path(diagnostic_dir).resolve() if diagnostic_dir else None
        for target in targets:
            if diagnostic_root and target:
                raise ValueError("Diagnostic runs do not publish sprite outputs; use diagnostic artifacts only.")
            if target is not None:
                path = asset_path(target)
                sibling = asset_path(_suffix(target, ".original"))
                if path.suffix.lower() != ".png" or path.exists() or sibling.exists():
                    raise ValueError(f"Choose a new .png output path with no existing .original.png sibling: {target}")
        if reference_image and reference_images:
            raise ValueError("Supply reference_image or reference_images, not both.")
        names = reference_images if reference_images is not None else ([reference_image] if reference_image else config.reference_images)
        references = [read_image(name) for name in names]
        chosen_steps = steps if steps is not None else (8 if sampler == "lcm" else 25)
        guidance = guidance_scale if guidance_scale is not None else (1.5 if sampler == "lcm" else 5.5)
        if init is not None and int(chosen_steps * strength) < 1:
            raise ValueError("Increase steps or strength so image-to-image can take at least one step.")
        strength_ref = reference_strength if reference_strength is not None else config.reference_strength
        lora = lora_strength if lora_strength is not None else config.lora_strength
        prompt_parts = ((config.prompt, prompt.strip(), config.perspective, config.lighting, config.proportions)
                        if require_no_truncation else
                        (prompt.strip(), config.prompt, config.perspective, config.lighting, config.proportions))
        style = ", ".join(part for part in prompt_parts if part)
        negative = ", ".join(part for part in (config.negative_prompt, negative_prompt) if part)
        seeds = _pick_seeds(seed, config.seeds, count)
        settings = self._hardware()
        dims = _dimensions(init.size if init else (width, height), settings.native_resolution)
        prepared, crop = _prepare(_flatten(init), dims) if init else (None, None)
        latent_mask = _prepare(mask, dims)[0] if mask is not None else None

        results = []
        if diagnostic_root:
            diagnostic_root.mkdir(parents=True, exist_ok=False)
            if names:
                references[0].save(diagnostic_root / "00_reference.png", format="PNG")
        with self.lock:
            for chosen_seed, target in zip(seeds, targets):
                image, seconds, peak, reserved, tokenization = self._infer(
                    style, negative, dims, chosen_seed, chosen_steps, guidance, lora, sampler,
                    prepared, latent_mask, strength, references, strength_ref, require_no_truncation,
                )
                if diagnostic_root:
                    image.save(diagnostic_root / "01_raw_generation.png", format="PNG")
                raw_name = _suffix(target, ".original") if target else f"outputs/generation-{uuid4().hex}.original.png"
                original = save(image, raw_name, "original") if not diagnostic_root and not publication_gate else None
                final_source = image.crop(crop) if crop else image
                if postprocess:
                    from .images import remove_background
                    stage = remove_background(final_source) if resolved_transparent else final_source
                    if diagnostic_root and resolved_transparent:
                        stage.save(diagnostic_root / "02_background_removed.png", format="PNG")
                    from .collection import downscale
                    finished, grid = downscale(stage, width, height, reduction_method)
                    if diagnostic_root:
                        finished.save(diagnostic_root / "03_resized.png", format="PNG")
                        finished.save(diagnostic_root / "05_post_processed.png", format="PNG")
                else:
                    finished, grid = image, None
                    if diagnostic_root:
                        image.save(diagnostic_root / "05_post_processed.png", format="PNG")
                if mask is not None:
                    finished = Image.composite(finished, init, mask)
                validation = None
                published_path = None
                candidate_artifacts = None
                if publication_gate:
                    from .art_validation import validate_artistic_sprite
                    validation = validate_artistic_sprite(finished, width, height)
                    if validation["status"] == "candidate_rejection":
                        from uuid import uuid4
                        candidate_id = uuid4().hex[:12]
                        candidate_root = f"outputs/diagnostics/artistic-candidates/{candidate_id}"
                        raw_candidate = save(image, f"{candidate_root}/01_raw.png", "candidate")
                        final_candidate = save(finished, f"{candidate_root}/02_candidate.png", "candidate")
                        candidate_artifacts = {"raw": raw_candidate, "processed": final_candidate}
                    else:
                        published_path = save(finished, target, "artistic-sprite")
                        original = save(image, _suffix(published_path, ".original"), "artistic-original")
                else:
                    published_path = ((original or save(finished, raw_name, "original"))
                                      if not postprocess else save(finished, target, "sprite")) if not diagnostic_root else None
                if diagnostic_root:
                    finished.save(diagnostic_root / "06_final_sprite.png", format="PNG")
                results.append({
                    "path": published_path, "width": finished.width, "height": finished.height,
                    "requested_width": width, "requested_height": height,
                    "grid": grid, "original_path": original, "seed": chosen_seed,
                    "native_width": dims[0], "native_height": dims[1],
                    "seconds": seconds, "peak_vram_bytes": peak, "peak_reserved_vram_bytes": reserved,
                    "steps": chosen_steps, "guidance_scale": guidance, "lora_strength": lora,
                    "sampler": sampler, "device": settings.device,
                    "prompt": style, "negative_prompt": negative, "references": names,
                    "reference_strength": strength_ref if names else None, "source": source,
                    "strength": strength if source else None,
                    "diagnostic_dir": str(diagnostic_root) if diagnostic_root else None,
                    "reduction_method": reduction_method, "validation": validation,
                    "asset_type": asset_type, "postprocessed": postprocess,
                    "candidate_artifacts": candidate_artifacts,
                    "tokenization": tokenization,
                })
        return results


def _suffix(name, suffix):
    path = Path(name)
    return str(path.with_name(f"{path.stem}{suffix}.png"))


def _variant_name(name, index):
    return _suffix(name, f"-{index:02d}-sprite") if name else None


def _pick_seeds(seed, seeds, count):
    limit = 2**53
    if seed is not None:
        return [(seed + index) % limit for index in range(count)]
    return [seeds[index] if index < len(seeds) else secrets.randbits(53) for index in range(count)]


def _dimensions(size, resolution):
    ratio = max(size)
    return tuple(max(512, round((side * resolution / ratio) / 64) * 64) for side in size)


def _flatten(image):
    white = Image.new("RGBA", image.size, "white")
    white.alpha_composite(image.convert("RGBA"))
    return white.convert("RGB")


def _prepare(image, dimensions):
    target = ImageOps.contain(image, dimensions, Image.Resampling.NEAREST)
    left = (dimensions[0] - target.width) // 2
    top = (dimensions[1] - target.height) // 2
    canvas = Image.new(image.mode, dimensions, 0 if image.mode == "L" else "white")
    canvas.paste(target, (left, top))
    return canvas, (left, top, left + target.width, top + target.height)


def _mask(name, sprite):
    mask = read_image(name)
    if sprite is None or mask.size != sprite.size:
        raise ValueError("Mask and sprite must have identical dimensions.")
    alpha = mask.getchannel("A")
    mask = alpha if alpha.getextrema()[0] < 255 else mask.convert("L")
    mask = mask.point(lambda value: 255 if value >= 128 else 0)
    if mask.getbbox() is None:
        raise ValueError("Mask has no selected pixels.")
    return mask


def _tokenization_report(pipe, prompt, negative):
    report = {"truncated": False, "encoders": {}}
    for name in ("tokenizer", "tokenizer_2"):
        tokenizer = getattr(pipe, name)
        limit = int(tokenizer.model_max_length)
        fields = {}
        for label, text in (("positive", prompt), ("negative", negative)):
            ids = tokenizer(text, add_special_tokens=True, truncation=False)["input_ids"]
            truncated = len(ids) > limit
            omitted = ids[limit-1:-1] if truncated else []
            fields[label] = {
                "token_count_with_special_tokens": len(ids), "limit": limit, "truncated": truncated,
                "truncated_suffix": tokenizer.decode(omitted, skip_special_tokens=True).strip() if omitted else "",
            }
            report["truncated"] = report["truncated"] or truncated
        report["encoders"][name] = fields
    report["truncated_suffixes"] = {
        f"{encoder}.{label}": value["truncated_suffix"]
        for encoder, fields in report["encoders"].items()
        for label, value in fields.items() if value["truncated"]
    }
    return report
