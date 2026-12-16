# Resumo da configuração Docker

- A imagem mantém `MCP_TRANSPORT=stdio` como padrão para preservar clientes MCP
  existentes que iniciam o processo pelo STDIO.
- `MCP_TRANSPORT=streamable-http` inicia o servidor Streamable HTTP em
  `0.0.0.0:8765`, com endpoint `/mcp`.
- O `docker-compose.yml` seleciona HTTP, usa `restart: unless-stopped`, publica
  `127.0.0.1:8765` no host e monta o diretório game-assets da raiz em `/workspace`.
- Consulte [DOCKER.md](DOCKER.md) para os comandos do WSL2 e a configuração MCP
  do Codex.
