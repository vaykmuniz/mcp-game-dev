# Pixel art no workspace

Este projeto integra MCPs para assets de jogo. Use **Pixel Art XL** para geração artística local, conceitos, variações e sprites; **Pixelbolt** para efeitos e animações procedurais determinísticas; **Aseprite** para inspeção e edição de pixels, paletas, camadas e frames; e o pipeline existente para pós-processamento e validação.

Consulte o [README](README.md) para instalação, configuração e ferramentas. O [guia de pixel art](PIXEL_ART.md) reúne as decisões de estilo, o fluxo de geração e o estado do guerreiro bárbaro.

## Arquivos e fluxo de trabalho

- Guarde as referências em `exemples/game-assets/` e os arquivos de trabalho em `outputs/`, na raiz. Nos MCPs, use caminhos relativos ao espaço compartilhado. O link `exemples/game-assets/outputs` mantém os caminhos relativos do Aseprite funcionais.
- Examine a geração original e a versão processada nas dimensões finais com `view_sprite`. Priorize silhueta, separação entre formas e consistência de iluminação. Registre a referência, a seed e os parâmetros dos estudos aproveitados.
- Para importar uma alternativa de uma sequência numerada, faça uma cópia do PNG com um nome sem número no final. Passe esse caminho para `aseprite.copy_sprite` e use a extensão `.aseprite` no destino.
- Confira os retoques no Aseprite com `view_sprite`. Para o bárbaro, entregue somente o arquivo `.aseprite`. Use PNGs como intermediários quando a ferramenta exigir.
- Use 64×64 por frame como padrão para personagens; 16×16, 32×32 ou 128×128 quando o asset exigir. Busque paleta compartilhada configurável (até 12 cores para personagens), alpha binário, silhueta/contorno legíveis, origem e apoio estáveis e nearest-neighbor. Não reduza nem quantize novamente um resultado que já cumpra esses padrões.
- Crie arquivos em `outputs/` e nunca sobrescreva assets aprovados. Prefira Pixelbolt para efeitos procedurais locais e Pixel Art XL para arte generativa local.
- Para animações de jogo, preserve PNGs individuais, spritesheet, metadados JSON e GIF de pré-visualização; use SpriteFrames Godot quando disponível. GIF não preserva transparência binária nem temporização exata.

## Serviços e verificações

- Use `mise run start:pixel-art-xl` / `mise run down:pixel-art-xl` para gerenciar Pixel Art XL em `127.0.0.1:8766`; use os mesmos prefixos por serviço para Aseprite, Stable Audio e Pixelbolt.
- Use `./test.sh --aseprite` para verificar o transporte e as ferramentas dos MCPs. Use `./test.sh --art` para validar a geração com pesos locais. Essa validação grava resultados em `outputs/validation/`.
- Pixelbolt usa stdio e não requer serviço persistente: `mise run setup:pixelbolt` instala; `mise run start:pixelbolt` mantém a sessão em foreground; Ctrl-C a encerra. `mise run down:pixelbolt` documenta essa propriedade sem matar sessões do cliente. O registro do Codex está no README.
