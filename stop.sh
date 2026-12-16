#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="$PWD/.pixel-workspace"
service=pixel-art-xl
module=pixel_art_xl.server
if [[ "${1:-}" == --audio ]]; then
    service=stable-audio
    module=stable_audio.server
fi
[[ -d "$state" ]] || exit 0
exec 9>"$state/$service.lock"
flock 9
pidfile="$state/$service.pid"
[[ -s "$pidfile" ]] || exit 0
read -r pid < "$pidfile"
ours() {
    [[ "$pid" =~ ^[1-9][0-9]*$ && -r /proc/$pid/cmdline ]] &&
        cmp -s "/proc/$pid/cmdline" <(printf '%s\0' "$state/$service-venv/bin/python" -m "$module")
}
if ours; then
    kill -TERM "$pid"
    for ((attempt=0; attempt<100; attempt++)); do
        ours || break
        sleep 0.2
    done
fi
if ours; then
    echo "O serviço $service ainda está encerrando. Consulte $state/$service.log." >&2
    exit 1
fi
: > "$pidfile"
