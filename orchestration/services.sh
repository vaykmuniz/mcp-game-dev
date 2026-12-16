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
result=0
case "$action" in
    setup) exec bash ./orchestration/setup.sh "$@" ;;
    up)
        bash ./start-aseprite.sh || result=1
        bash ./start.sh || result=1
        if bash ./start.sh --audio; then
            bash ./orchestration/audio.sh check || result=1
        else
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
