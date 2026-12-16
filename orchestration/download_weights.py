"""Populate the workspace's local inference cache."""

if __name__ == "__main__":
    raise SystemExit("O instalador Pixie foi desativado. Use ./install.sh e ./start.sh para Pixel Art XL.")

import sys
from pathlib import Path

from huggingface_hub import snapshot_download

cache = Path(sys.argv[1])
pixie_files = ["config.json", "model.safetensors", "palette.npy"]


def download(repo, revision, files, destination):
    snapshot_download(repo, revision=revision, allow_patterns=files, local_dir=destination)
    missing = [name for name in files if not (destination / name).is_file()]
    if missing:
        raise RuntimeError(f"Incomplete model cache for {repo}: {', '.join(missing)}")


for name, revision in {
    "pixie-16": "9ad1c8e8f5c27822449cf3a83f91baaf12332b90",
    "pixie-32": "1b0dc517836be244e64e6517a48e86c647addb4a",
}.items():
    download(f"EmilioSchwaiger/{name}", revision, pixie_files, cache / name)

download("openai/clip-vit-large-patch14", "32bd64288804d66eefd0ccbe215aa642df71cc41",
         ["model.safetensors", "tokenizer.json"], cache / "clip")
