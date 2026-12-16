# Aseprite MCP com Docker

O servidor mantém o transporte STDIO como padrão e oferece Streamable HTTP em `/mcp`.
O Compose configura o modo HTTP e publica a porta somente em `127.0.0.1` do host.
O diretório game-assets da raiz é montado como `/workspace` no container, permitindo
que as ferramentas abram e salvem sprites do projeto usando caminhos em `/workspace`.

## Iniciar no WSL2

No terminal WSL2, entre no repositório e suba o serviço:

```bash
cd /caminho/para/workspace/aseprite-mcp
docker compose up -d --build
```

O Compose usa `ASEPRITE_DOCKER_PATH` em `.env` para selecionar um executável Linux disponível dentro do container.

O endpoint ficará disponível localmente em `http://127.0.0.1:8765/mcp`.
Para acompanhar a inicialização e parar o serviço:

```bash
docker compose logs -f aseprite-mcp
docker compose down
```

O container usa `restart: unless-stopped`, então reinicia automaticamente após
reinicializações do Docker, até ser parado explicitamente.

## Configurar no Codex

Adicione o servidor remoto Streamable HTTP à configuração MCP do Codex:

```bash
codex mcp add aseprite --url http://127.0.0.1:8765/mcp
```

Confira a configuração com `codex mcp list`. Reinicie/recarregue a sessão do Codex
se o servidor não aparecer imediatamente. Para remover a configuração:

```bash
codex mcp remove aseprite
```

## Transporte STDIO

Sem `MCP_TRANSPORT`, o processo usa STDIO como antes. Para selecionar explicitamente:

```bash
MCP_TRANSPORT=stdio uv run -m aseprite_mcp
```

O modo HTTP também pode ser executado sem Compose com `MCP_TRANSPORT=streamable-http`;
o container escuta em `0.0.0.0:8765` e o servidor nativo em `127.0.0.1:8765`. Ambos atendem em `/mcp`.
