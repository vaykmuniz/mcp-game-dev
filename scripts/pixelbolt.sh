#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

PIXELBOLT_VERSION="${PIXELBOLT_VERSION:-0.25.0}"
PIXELBOLT_HOME="$PWD/.pixel-workspace/pixelbolt"
PIXELBOLT_BIN="$PIXELBOLT_HOME/node_modules/pixelbolt/bin/pixelbolt.js"
PIXELBOLT_OUT="$PWD/outputs/pixelbolt"
PIXELBOLT_ROOT="$PWD/game-assets"

usage() { echo "Uso: $0 {install|update|check|mcp|down|validate}" >&2; exit 2; }

install_pixelbolt() {
    mkdir -p "$PIXELBOLT_HOME"
    local version="$PIXELBOLT_VERSION"
    if [[ "${1:-}" == latest ]]; then version=latest; fi
    npm install --prefix "$PIXELBOLT_HOME" --no-save --no-package-lock "pixelbolt@$version"
}

check_install() {
    if [[ ! -f "$PIXELBOLT_BIN" ]]; then
        echo "Pixelbolt ausente. Execute: mise run setup:pixelbolt" >&2
        return 1
    fi
    node -e 'const p=require(process.argv[1]); console.log(`Pixelbolt ${p.version}`)' "$PIXELBOLT_HOME/node_modules/pixelbolt/package.json"
    node "$PIXELBOLT_BIN" help >/dev/null
    mkdir -p "$PIXELBOLT_OUT"
    local response
    response="$(printf '%s\n' \
        '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"workspace-health-check","version":"1.0.0"}}}' \
        '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
        '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
        | node "$PIXELBOLT_BIN" mcp --root "$PIXELBOLT_ROOT" --out "$PIXELBOLT_OUT")"
    printf '%s' "$response" | node scripts/check_pixelbolt_mcp.mjs
}

[[ $# -ge 1 ]] || usage
action="$1"
shift
case "$action" in
    install) install_pixelbolt ;;
    update) install_pixelbolt latest ;;
    check) check_install ;;
    mcp)
        check_install >/dev/null
        mkdir -p "$PIXELBOLT_OUT"
        exec node "$PIXELBOLT_BIN" mcp --root "$PIXELBOLT_ROOT" --out "$PIXELBOLT_OUT"
        ;;
    down)
        echo "Pixelbolt usa stdio: feche a sessão Codex que iniciou o servidor. Este comando não encerra processos MCP de outros clientes."
        ;;
    validate)
        check_install >/dev/null
        mkdir -p "$PIXELBOLT_OUT"
        validation_out="${PIXELBOLT_VALIDATION_DIR:-$PIXELBOLT_OUT/validation-effect-smoke}"
        if [[ "$validation_out" != /* ]]; then validation_out="$PWD/$validation_out"; fi
        if [[ -e "$validation_out" ]]; then
            echo "Saída já existe; preservada: $validation_out" >&2
            exit 1
        fi
        validation_work="$(mktemp -d "$PIXELBOLT_HOME/validation-run.XXXXXX")"
        validation_source="$validation_work/validation-effect.fx.json"
        validation_recipe="$validation_work/validation-effect.pixel.json"
        validation_metadata="$validation_work/validation-effect.json"
        repeat_out="$validation_work/repeat"
        node scripts/prepare_pixelbolt_validation.mjs "$PIXELBOLT_HOME/node_modules/pixelbolt/examples/dust-puff.fx.json" "$validation_source" 19437
        node "$PIXELBOLT_BIN" compile "$validation_source" --out "$validation_recipe" --metadata "$validation_metadata"
        node "$PIXELBOLT_BIN" render "$validation_recipe" --out "$validation_out" --gif --look --expect '{"width":64,"height":24,"frames":12,"colors":5,"transparent":true,"loop":false,"gifScale":1}'
        node "$PIXELBOLT_BIN" render "$validation_recipe" --out "$repeat_out" --gif --look --expect '{"width":64,"height":24,"frames":12,"colors":5,"transparent":true,"loop":false,"gifScale":1}'
        node scripts/write_pixelbolt_metadata.mjs "$validation_recipe" "$validation_out/dust-puff.atlas.json" "$validation_out/pixelbolt.metadata.json" 19437
        node scripts/validate_pixelbolt_export.mjs "$validation_out"
        node scripts/compare_pixelbolt_outputs.mjs "$validation_out" "$repeat_out"
        ;;
    *) usage ;;
esac
