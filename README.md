# MCPs locais para assets de jogos

Use [mise](https://mise.jdx.dev/) para instalar e executar os serviços deste workspace. Instale o `mise` e `uv`; Pixel Art XL também requer espaço para baixar os modelos. Execute os comandos na raiz do projeto.

## Serviços

| Conjunto | O que faz | Repositório original |
| --- | --- | --- |
| Pixel Art XL | Gera e edita sprites localmente. | [pixel-art-xl](https://huggingface.co/nerijs/pixel-art-xl) · [Diffusers](https://github.com/huggingface/diffusers) |
| Aseprite MCP | Inspeciona e edita sprites, paletas, camadas e frames no Aseprite. | [aseprite-mcp](https://github.com/diivi/aseprite-mcp) |
| Pixelbolt | Cria efeitos pixel art procedurais e animações via MCP stdio. | [Pixelbolt](https://github.com/alenlawrence/pixelbolt) |
| Stable Audio | Gera efeitos e trilhas de áudio localmente. | [stable-audio-3](https://github.com/Stability-AI/stable-audio-3) |
| Pixie (legado) | Gerador de sprites anterior, mantido neste workspace para referência. | [Pixie](https://github.com/EmilioSchwaiger/Pixie) |

## Pixel Art XL

`./install.sh --core` instala SDXL Base 1.0, o VAE corrigido para FP16 e o LoRA de nerijs. A instalação completa também baixa LCM e IP-Adapter.

Por padrão, `generate_sprite`, `start_sprite_job` e `generate_variations` usam o texto fornecido, Euler, 25 passos, guidance 5.5 e LoRA 1.0. O PNG `.original.png` mantém a resolução nativa e o fundo. Largura e altura orientam a proporção. Perfis, referências e pós-processamento são opcionais.

Para comparar resultados, use o mesmo prompt e a mesma seed. Para reduzir de 1024 × 1024 para 128 × 128 sem alterar o original, use `pixel_perfect_downscale` com `method="nearest"`.

## Comandos básicos

Instale cada conjunto uma vez:

```bash
mise run setup:pixel-art-xl
mise run setup:aseprite
mise run setup:pixelbolt
mise run setup:stable-audio
mise run setup:pixel-art-cleanup
```

Suba os serviços HTTP conforme necessário:

```bash
mise run start:pixel-art-xl
mise run start:aseprite
mise run start:stable-audio
mise run start:pixel-art-cleanup
```

Pixelbolt usa stdio e inicia em primeiro plano na sessão do cliente MCP:

```bash
mise run start:pixelbolt
```

Encerre os serviços HTTP com `mise run down:<conjunto>`, por exemplo `mise run down:aseprite` ou `mise run down:pixel-art-cleanup`. Para Pixelbolt, encerre a sessão do cliente ou use Ctrl-C.

Para detalhes sobre o fluxo de pixel art e o guerreiro bárbaro, consulte [PIXEL_ART.md](PIXEL_ART.md).
