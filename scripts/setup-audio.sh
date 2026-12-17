#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
state="$PWD/.pixel-workspace"
venv="$state/stable-audio-venv"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$state/uv-cache}"
export UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-$state/python}"
mkdir -p "$state"
exec 9>"$state/stable-audio-setup.lock"
flock 9
uv venv --allow-existing --python 3.10 "$venv"
uv pip install --python "$venv/bin/python" -r stable_audio/requirements.txt
"$venv/bin/python" -m stable_audio.cli check
