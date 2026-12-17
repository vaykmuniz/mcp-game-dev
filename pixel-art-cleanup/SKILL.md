---
name: pixel-art-cleanup
description: Use o adaptador MCP do ai2pixelart para limpar pseudo-pixel-art, inspecionar grade e comparar parâmetros.
---

# Pixel Art Cleanup (ai2pixelart)

Este MCP chama a pipeline clássica upstream ai2pixelart. A conexão MCP chama-se `pixel-art-cleanup` e usa `http://127.0.0.1:8768/mcp`.

- `analyze_pixel_clusters`: antes de limpar, verifica paleta, alpha e grade global detectada.
- `cleanup_pixel_art`: processa com CPU. Use `max_colors=0` e `pitch=0` para deixar o upstream inferir valores. `granularity`, `merge_de`, `denoise`, `smooth` e uma paleta forçada podem ser definidos conforme necessário.
- `compare_cleanup_variants`: gera original, detalhe fino, padrão e coarse em uma galeria ampliada nearest-neighbor.

Revise a galeria antes de escolher uma saída. O upstream foi desenvolvido para pseudo-pixel-art gerada por IA com uma grade global. Pode alterar resolução e paleta. O adaptador transporta alpha para a resolução de saída por nearest-neighbor, mas a imagem merece revisão visual; nunca sobrescreva a fonte ou asset aprovado.

Use `mise run setup:pixel-art-cleanup` para instalar, `mise run start:pixel-art-cleanup` para iniciar e `mise run down:pixel-art-cleanup` para encerrar. Para manutenção, use `mise run pixel-art-cleanup:test` e `mise run pixel-art-cleanup:benchmark`. O projeto não inclui a extra neural: a abordagem padrão é clássica, CPU, sem GPU ou download de pesos.

Considere os termos PolyForm Noncommercial 1.0.0 do código upstream antes de utilizar ou redistribuir o software.
