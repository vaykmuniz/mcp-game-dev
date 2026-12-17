# Validação artística no WSL2

A amostra inclui 24 originais SDXL de 768 × 768. Renderizei quatro seeds por categoria com o perfil `medieval`, oito passos LCM, guidance 1,5 e LoRA Pixel Art XL a 1,2. Cada original passou pelo mesmo acabamento para 32 × 32 e 64 × 64. O hardware foi uma RTX 3050 Laptop de 4 GiB com CUDA 12.8, FP16, offload sequencial e cerca de 11,5 GiB de RAM no WSL.

- [Folha com os 24 originais e as duas resoluções finais](../exemples/game-assets/outputs/validation/refined/comparison.png)
- [Medições, seeds e caminhos dos arquivos](../exemples/game-assets/outputs/validation/refined/measurements.json)
- [Seis resultados selecionados em PNG e Aseprite](../exemples/game-assets/outputs/validation/selected/manifest.json)
- [Folha com os seis PNGs legados do Pixie](../exemples/game-assets/outputs/validation/pixie.png)

## Revisão visual

| Categoria | Seleção | Observações |
| --- | --- | --- |
| Guerreiro | #1 · 19437 | Armadura laranja legível, contorno completo e sombras metálicas separadas. A espada e os detalhes do elmo ficam mais claros em 64 pixels. |
| Mago | #2 · 31059 | Capuz roxo e cajado legíveis nas duas resoluções. O ajuste de fundo retirou a moldura de outra alternativa. |
| Criatura | #1 · 19437 | Cabeça baixa, garras e olhos luminosos formam uma silhueta sombria. As opções #2 e #4 deixaram sombras maiores no chão. |
| Espada | #4 · 71231 | Lâmina única na diagonal, com guarda espessa e cor distinta no punho. A #1 acrescentou uma segunda forma e a #3 produziu uma moldura fina antes do acabamento. |
| Árvore | #3 · 58103 | Copa larga com grupos de folhas e raízes distintas. A redução a 32 pixels simplificou a textura sem perder o contorno. |
| Construção | #4 · 71231 | Fachada inteira e telhado legível. A #3 aproximou demais a câmera e preencheu quase todo o quadro. |

A paleta compartilhada manteve sombras frias e acentos quentes entre as categorias. Alguns resultados saíram mais frontais que a perspectiva de três quartos pedida pelo perfil. Sombras projetadas e pequenos detalhes destacados ainda exigem seleção visual ou retoque. O IP-Adapter manteve a armadura e a pose geral do personagem de referência, com parte do laranja ainda visível no pedido de armadura roxa.

Os PNGs do Pixie preservados incluem poções claras em resolução baixa e guerreiros de laranja mais saturado. Nesta amostra, o SDXL produziu guerreiros com anatomia e materiais mais definidos e deu mais variação de pose, armadura e equipamento entre seeds. A comparação é visual. Os dados disponíveis do Pixie são os PNGs e suas dimensões.

## Medições e integração

- A grade detectada foi de oito pixels nativos em cada eixo nas 24 imagens refinadas.
- Os 48 PNGs passaram na verificação de RGBA binário, pixels visíveis e cores opacas da paleta. A cobertura transparente variou de 9,08% a 91,60% em 32 × 32 e de 9,20% a 91,21% em 64 × 64.
- A mediana na difusão e decodificação foi de 38,29 s por imagem, com intervalo de 33,00 a 72,05 s. O maior pico registrado pelo PyTorch foi de 676 MiB alocados e 734 MiB reservados. Os valores são da GPU durante a inferência e não incluem alocações do Windows ou de outros processos.
- A validação local verificou os dez esquemas MCP, o preview PNG, as paletas GPL e HEX, img2img, referência, múltiplas seeds e inpainting. O Aseprite abriu e exportou um PNG com RGBA idêntico. Um segundo teste alterou um único pixel pelo editor e conferiu o PNG final. [Medições de integração](../exemples/game-assets/outputs/validation/final-integration/integration.json)
