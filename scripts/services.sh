#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if (( $# == 0 )); then
    echo "Uso: $0 {setup|up|status|down}" >&2
    exit 2
fi
action="$1"
shift
if [[ "$action" == up || "$action" == down ]] && (( $# > 0 )); then
    echo "Uso: $0 $action" >&2
    exit 2
fi
mkdir -p .pixel-workspace
exec 9>.pixel-workspace/services.lock
flock 9
result=0
case "$action" in
    setup) exec bash ./scripts/setup.sh "$@" ;;
    up)
        if ! bash ./start-aseprite.sh; then
            echo "Falha ao iniciar/verificar Aseprite MCP (127.0.0.1:8765). Consulte .pixel-workspace/aseprite-mcp.log." >&2
            result=1
        fi
        if ! bash ./start.sh; then
            echo "Falha ao iniciar/verificar Pixel Art XL (127.0.0.1:8766). Consulte .pixel-workspace/pixel-art-xl.log." >&2
            result=1
        fi
        if bash ./start.sh --audio; then
            if ! bash ./scripts/audio.sh check; then
                echo "Stable Audio iniciou, mas a verificação MCP falhou (127.0.0.1:8767). Consulte .pixel-workspace/stable-audio.log." >&2
                result=1
            fi
        else
            echo "Falha ao iniciar/verificar Stable Audio (127.0.0.1:8767). Consulte .pixel-workspace/stable-audio.log." >&2
            result=1
        fi
        ;;
    status) exec bash ./test.sh "$@" ;;
    down)
        bash ./stop.sh || result=1
        bash ./stop.sh --audio || result=1
        ;;
    *) echo "Ação desconhecida: $action" >&2; exit 2 ;;
esac
exit "$result"
