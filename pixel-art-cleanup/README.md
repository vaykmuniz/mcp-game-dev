# pixel-art-cleanup MCP

Este workspace expõe o backend upstream [ArneKummerow/ai2pixelart](https://github.com/ArneKummerow/ai2pixelart) por um adaptador FastMCP. O nome de conexão é `pixel-art-cleanup` e o endpoint Streamable HTTP permanece em `http://127.0.0.1:8768/mcp`.

O MCP é independente de Pixel Art XL, Pixelbolt e Aseprite: recebe um caminho PNG e usa o pipeline clássico `ai2pixelart` para detectar uma grade global, reduzir pseudo-pixel-art à resolução da grade e organizar a paleta. A abordagem clássica funciona em CPU e não requer pesos ou GPU. O MCP não instala a extra opcional neural.

## Setup e tasks

Da raiz do workspace:

```bash
mise run setup:pixel-art-cleanup
mise run start:pixel-art-cleanup
mise run down:pixel-art-cleanup
mise run pixel-art-cleanup:test
mise run pixel-art-cleanup:benchmark
```

Python 3.11 e dependências gerenciadas pelo uv. `mise.toml` usa prefixo de task para não conflitar com os outros MCPs do repositório.

## Ferramentas MCP

- `analyze_pixel_clusters`: inspeciona resolução, transparência, paleta e grade detectada.
- `cleanup_pixel_art`: chama a pipeline clássica upstream com controles de paleta, pitch, granularity, denoise e smooth.
- `compare_cleanup_variants`: cria variantes simples, com mais detalhe e mais grosseira, além de galeria nearest-neighbor.

O upstream trabalha em RGB e pode alterar a resolução ao inferir a grade. O adaptador reinsere o alpha do original por nearest-neighbor na dimensão resultante. A abordagem é voltada a imagens de pseudo-pixel-art com uma grade global; não promete preservar sempre a resolução ou todos os pixels de uma imagem de pixel art já limpa. Revise as variantes antes de substituir qualquer asset e mantenha o original.

## Benchmark

O comando de benchmark usa PNGs existentes em `exemples/game-assets/` e `outputs/`, sem modificar fontes. Salva variantes, galerias comparativas e metadados em `outputs/pixel-art-cleanup/`.

## Licença upstream

O código ai2pixelart é distribuído sob PolyForm Noncommercial 1.0.0; pesos têm licença CC BY-NC 4.0. Esta configuração instala somente o pacote base, sem pesos neurais. Consulte as licenças do upstream antes de usar ou redistribuir o software, especialmente em contexto comercial.
