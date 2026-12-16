#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python="$PWD/.pixel-workspace/pixel-art-xl-venv/bin/python"
[[ -x "$python" ]] || { echo "Execute ./install.sh primeiro." >&2; exit 1; }
case "${1:-}" in
    --art) shift; exec "$python" -m pipelines.validate "$@" ;;
    --integration) shift; exec "$python" -m pipelines.integration "$@" ;;
    *) exec "$python" -m pipelines.check "$@" ;;
esac
