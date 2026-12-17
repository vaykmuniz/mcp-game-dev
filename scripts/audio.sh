#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python="$PWD/.pixel-workspace/stable-audio-venv/bin/python"
[[ -x "$python" ]] || { echo "Execute mise run setup:stable-audio primeiro." >&2; exit 1; }
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec "$python" -m stable_audio.cli "$@"
