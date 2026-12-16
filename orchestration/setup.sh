#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
result=0
bash ./install.sh "$@" || result=1
bash ./orchestration/setup-audio.sh || result=1
exit "$result"
