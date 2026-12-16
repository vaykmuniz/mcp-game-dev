#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="$PWD/.pixel-workspace"
venv="$state/pixel-art-xl-venv"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$state/uv-cache}"
uv venv --allow-existing --python 3.12 "$venv"
uv pip install --python "$venv/bin/python" --torch-backend "${PIXEL_ART_XL_TORCH_BACKEND:-auto}" -r requirements.txt
HF_HUB_DISABLE_XET="${HF_HUB_DISABLE_XET:-1}" "$venv/bin/python" -m pixel_art_xl.weights "$@"
