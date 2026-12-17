#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="$PWD/.pixel-workspace"
server="$PWD/aseprite-mcp"
python="$server/.venv/bin/python"
assets="$PWD/exemples/game-assets"
pidfile="$state/aseprite-mcp.pid"
[[ -x "$python" ]] || { echo "Prepare o ambiente nativo em aseprite-mcp/.venv." >&2; exit 1; }

mkdir -p "$state"
exec 9>"$state/aseprite-mcp.lock"
flock 9
check=("$python" -m pipelines.check --aseprite-only)
if "${check[@]}" 2>/dev/null; then
    for process in /proc/[0-9]*; do
        pid="${process##*/}"
        if [[ -r "$process/cmdline" ]] &&
            cmp -s "$process/cmdline" <(printf '%s\0' "$python" -m aseprite_mcp) &&
            [[ "$(readlink -- "$process/cwd" 2>/dev/null || true)" == "$server" ]]; then
            printf '%s\n' "$pid" > "$pidfile"
            break
        fi
    done
    exit 0
fi

(
    cd -- "$server"
    export ASEPRITE_MCP_ASSET_DIR="$assets" ASEPRITE_MCP_HOST=127.0.0.1
    export MCP_TRANSPORT=streamable-http
    exec nohup setsid "$python" -m aseprite_mcp
) 9>&- </dev/null >>"$state/aseprite-mcp.log" 2>&1 &
pid=$!
printf '%s\n' "$pid" > "$pidfile"

if ! "${check[@]}" --attempts 12; then
    echo "Consulte $state/aseprite-mcp.log." >&2
    exit 1
fi
