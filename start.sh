#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="$PWD/.pixel-workspace"
service=pixel-art-xl
module=pixel_art_xl.server
setup="./install.sh"
check=()
if [[ "${1:-}" == --audio ]]; then
    shift
    service=stable-audio
    module=stable_audio.server
    setup="mise run setup:stable-audio"
    check=(--audio-only)
fi
python="$state/$service-venv/bin/python"
[[ -x "$python" ]] || { echo "Execute $setup primeiro." >&2; exit 1; }
exec 9>"$state/$service.lock"
flock 9
pidfile="$state/$service.pid"
command=("$python" -m "$module")
ours() {
    [[ "$1" =~ ^[1-9][0-9]*$ && -r /proc/$1/cmdline ]] &&
        cmp -s "/proc/$1/cmdline" <(printf '%s\0' "${command[@]}")
}
if [[ -s "$pidfile" ]]; then
    read -r pid < "$pidfile"
    if ours "$pid"; then
        exec "$python" -m pipelines.check "${check[@]}" --attempts 4
    fi
fi
if [[ "${1:-}" == --foreground ]]; then
    printf '%s\n' "$$" > "$pidfile"
    flock -u 9
    exec "${command[@]}" 9>&-
fi
nohup setsid "${command[@]}" 9>&- </dev/null >>"$state/$service.log" 2>&1 &
pid=$!
printf '%s\n' "$pid" > "$pidfile"
if ! "$python" -m pipelines.check "${check[@]}" --attempts 12 || ! ours "$pid"; then
    echo "Veja $state/$service.log." >&2
    exit 1
fi
