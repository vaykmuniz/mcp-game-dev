#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
state="$PWD/.pixel-workspace"
[[ -d "$state" ]] || exit 0
exec 9>"$state/aseprite-mcp.lock"
flock 9
pidfile="$state/aseprite-mcp.pid"
[[ -s "$pidfile" ]] || { echo "Nenhum PID do Aseprite MCP iniciado por este workspace está registrado."; exit 0; }
read -r pid < "$pidfile"
if [[ ! "$pid" =~ ^[1-9][0-9]*$ || ! -r "/proc/$pid/cmdline" ]]; then
    : > "$pidfile"
    exit 0
fi
python="$PWD/aseprite-mcp/.venv/bin/python"
ours() {
    [[ -r "/proc/$pid/cmdline" ]] &&
        cmp -s "/proc/$pid/cmdline" <(printf '%s\0' "$python" -m aseprite_mcp)
}
if ! ours; then
    echo "PID $pid não corresponde ao Aseprite MCP deste workspace; processo preservado." >&2
    exit 1
fi
kill -TERM "$pid"
for ((attempt=0; attempt<100; attempt++)); do
    ours || break
    sleep 0.2
done
if ours; then
    echo "O Aseprite MCP ainda está encerrando. Consulte $state/aseprite-mcp.log." >&2
    exit 1
fi
: > "$pidfile"
