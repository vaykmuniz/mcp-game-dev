#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

state="$PWD/.pixel-workspace"
pidfile="$state/pixel-art-cleanup.pid"
lockfile="$state/pixel-art-cleanup.lock"
project="$PWD/pixel-art-cleanup"
python="$project/.venv/bin/python"

start() {
    [[ -x "$python" ]] || { echo "Execute mise run setup:pixel-art-cleanup primeiro." >&2; exit 1; }
    mkdir -p "$state"
    exec 9>"$lockfile"
    flock 9
    if [[ -s "$pidfile" ]]; then
        read -r pid < "$pidfile"
        if [[ "$pid" =~ ^[1-9][0-9]*$ && -r "/proc/$pid/cmdline" ]] && ours "$pid"; then
            exit 0
        fi
        : > "$pidfile"
    fi
    (
        cd -- "$project"
        exec nohup setsid "$python" -m pixel_art_cleanup.server
    ) 9>&- </dev/null >>"$state/pixel-art-cleanup.log" 2>&1 &
    pid=$!
    printf '%s\n' "$pid" > "$pidfile"
    for ((attempt=0; attempt<100; attempt++)); do
        if curl --silent --fail --output /dev/null \
            -H 'Accept: application/json, text/event-stream' \
            -H 'Content-Type: application/json' \
            --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"workspace-health-check","version":"1.0.0"}}}' \
            http://127.0.0.1:8768/mcp; then exit 0; fi
        if ! ours "$pid"; then break; fi
        sleep 0.2
    done
    echo "Pixel Art Cleanup não iniciou; consulte $state/pixel-art-cleanup.log." >&2
    exit 1
}

ours() {
    local pid="$1"
    [[ -r "/proc/$pid/cmdline" ]] &&
        cmp -s "/proc/$pid/cmdline" <(printf '%s\0' "$python" -m pixel_art_cleanup.server) &&
        [[ "$(readlink -- "/proc/$pid/cwd" 2>/dev/null || true)" == "$project" ]]
}

down() {
    [[ -d "$state" ]] || exit 0
    mkdir -p "$state"
    exec 9>"$lockfile"
    flock 9
    [[ -s "$pidfile" ]] || { echo "Nenhum Pixel Art Cleanup iniciado por este workspace está registrado."; exit 0; }
    read -r pid < "$pidfile"
    if [[ ! "$pid" =~ ^[1-9][0-9]*$ || ! -r "/proc/$pid/cmdline" ]]; then : > "$pidfile"; exit 0; fi
    if ! ours "$pid"; then echo "PID $pid não corresponde ao Pixel Art Cleanup deste workspace; processo preservado." >&2; exit 1; fi
    kill -TERM "$pid"
    for ((attempt=0; attempt<100; attempt++)); do
        ours "$pid" || break
        sleep 0.2
    done
    if ours "$pid"; then echo "Pixel Art Cleanup ainda está encerrando. Consulte $state/pixel-art-cleanup.log." >&2; exit 1; fi
    : > "$pidfile"
}

case "${1:-}" in
    start) start ;;
    down) down ;;
    *) echo "Uso: $0 {start|down}" >&2; exit 2 ;;
esac
