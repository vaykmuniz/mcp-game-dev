"""Download only the files consumed by the selected Diffusers pipelines."""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".pixel-workspace" / "sdxl"
BASE = "stabilityai/stable-diffusion-xl-base-1.0"
PIXEL = "nerijs/pixel-art-xl"
LCM = "latent-consistency/lcm-lora-sdxl"
IP = "h94/IP-Adapter"
VAE = "madebyollin/sdxl-vae-fp16-fix"
PIXEL_FILE = "pixel-art-xl.safetensors"
LCM_FILE = "pytorch_lora_weights.safetensors"
VAE_FILE = "diffusion_pytorch_model.safetensors"
IP_FILE = "sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors"
ENCODER = "models/image_encoder"
VARIANT = "fp16"
BASE_FILES = ["model_index.json", "scheduler/scheduler_config.json"]
for name in ("tokenizer", "tokenizer_2"):
    BASE_FILES.extend(f"{name}/{file}" for file in ("*.json", "merges.txt"))
for name, file in (
    ("unet", "diffusion_pytorch_model"),
    ("text_encoder", "model"), ("text_encoder_2", "model"),
):
    BASE_FILES.extend((f"{name}/config.json", f"{name}/{file}.{VARIANT}.safetensors"))
SPEC = {
    BASE: BASE_FILES,
    PIXEL: [PIXEL_FILE],
    LCM: [LCM_FILE],
    VAE: ["config.json", VAE_FILE],
    IP: [IP_FILE, f"{ENCODER}/config.json", f"{ENCODER}/model.safetensors"],
}
REVISION = {
    BASE: "462165984030d82259a11f4367a4eed129e94a7b",
    PIXEL: "8bf4a4d9ea283e00a51fafda8e0539f8248ea037",
    LCM: "a18548dd4956b174ec5b0d78d340c8dae0a129cd",
    VAE: "207b116dae70ace3637169f1ddd2434b91b3a8cd",
    IP: "018e402774aeeddd60609b4ecdb7e298259dc729",
}


def model_path(repo):
    cache = Path(os.environ.get("PIXEL_ART_XL_MODEL_DIR", str(CACHE))).expanduser()
    return cache / repo


def main():
    load_dotenv(ROOT / ".env")
    from huggingface_hub import snapshot_download

    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--core", action="store_true", help="Install only SDXL, Pixel Art XL and the fixed VAE")
    selection.add_argument("--reference-only", action="store_true")
    args = parser.parse_args()
    repos = [IP] if args.reference_only else [BASE, PIXEL, VAE]
    if not (args.core or args.reference_only):
        repos.extend([LCM, IP])
    for repo in repos:
        print(f"Installing {repo}", flush=True)
        snapshot_download(
            repo, revision=REVISION[repo], allow_patterns=SPEC[repo],
            local_dir=model_path(repo), max_workers=5,
        )


if __name__ == "__main__":
    main()
