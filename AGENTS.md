# Pixel art no workspace

Este projeto integra dois MCPs para produzir assets de jogo. Use o **Pixel Art XL** para gerar sprites, explorar variações e editar por referência. Use o **Aseprite** para corrigir pixels e paletas, organizar camadas e montar animações.

Consulte o [README](README.md) para instalação, configuração e ferramentas. O [guia de pixel art](PIXEL_ART.md) reúne as decisões de estilo, o fluxo de geração e o estado do guerreiro bárbaro.

## Arquivos e fluxo de trabalho

- Guarde as referências em `game-assets/` e os arquivos de trabalho em `outputs/`, na raiz. Nos MCPs, use caminhos relativos ao espaço compartilhado. O link `game-assets/outputs` mantém os caminhos relativos do Aseprite funcionais.
- Examine a geração original e a versão processada nas dimensões finais com `view_sprite`. Priorize silhueta, separação entre formas e consistência de iluminação. Registre a referência, a seed e os parâmetros dos estudos aproveitados.
- Para importar uma alternativa de uma sequência numerada, faça uma cópia do PNG com um nome sem número no final. Passe esse caminho para `aseprite.copy_sprite` e use a extensão `.aseprite` no destino.
- Confira os retoques no Aseprite com `view_sprite`. Para o bárbaro, entregue somente o arquivo `.aseprite`. Use PNGs como intermediários quando a ferramenta exigir.

## Serviços e verificações

- Use `mise run up` e `mise run down` para gerenciar o Pixel Art XL em `127.0.0.1:8766`. O Aseprite nativo tem processo próprio em `127.0.0.1:8765`.
- Use `./test.sh --aseprite` para verificar o transporte e as ferramentas dos MCPs. Use `./test.sh --art` para validar a geração com pesos locais. Essa validação grava resultados em `outputs/validation/`.
