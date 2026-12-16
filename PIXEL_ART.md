# Guia de pixel art

## Identidade das peças

- Cada peça representa uma emoção. Dê a ela uma silhueta, postura e expressão que comuniquem essa emoção no tamanho em que aparece no jogo.
- Para as peças do bem, use laranja e amarelo como base, com azul-ciano para acentos e vermelho onde fizer sentido no desenho. Amplie a paleta com parcimônia. Atribua uma função a cada cor e agrupe os pixels em áreas chapadas.
- O bárbaro representa a **Coragem**. Preserve a crista, a barba, os punhos largos e as proporções compactas. Use a folha original de personagens como referência de identidade e paleta. Amostras de trabalho servem para revisão do desenho.

## Forma e contraste

- Para vistas retas de frente e de costas, mantenha a cabeça proporcional e centrada sobre o tronco. Alinhe olhos e ombros na pose de frente. Na pose de costas, construa a nuca, os ombros e a sombra do dorso para que a orientação seja clara. Uma figura espelhada pode continuar sugerindo o peito ou o umbigo.
- Separe barba e rosto com um contraste de valor. Uma barba escura em bloco funciona melhor que amarelo espalhado pelos olhos, pela boca e pela crista. Reserve os realces para os pontos que ajudam a reconhecer a forma.
- Mantenha o contorno escuro contínuo e retire detalhes isolados que competem com a silhueta. Verifique as junções entre cabeça e ombros, braços e tronco, e entre as pernas.
- Confira o alfa percorrendo os pixels transparentes conectados à borda da célula. Revise os pixels transparentes isolados dentro da silhueta e preserve aberturas intencionais ligadas ao fundo.

## Geração e revisão

- Use uma referência aprovada e peça uma vista e uma mudança principal por chamada. Coloque a orientação no início do prompt, por exemplo `strict front view, level eyes and shoulders` ou `strict rear view, visible nape and back of shoulders`. Para a vista traseira, inclua `face, eyes, chest, navel` no negative prompt e confirme o resultado visualmente.
- Se a referência frontal dominar a geração de costas, teste reduzir `reference_strength` com a mesma seed e os demais parâmetros fixos. Use `edit_sprite_region` com máscara do tamanho da imagem para ajustes localizados. Use `edit_sprite` com força baixa quando quiser preservar a pose.
- Passe a paleta do asset explicitamente. Se o modelo exigir outra altura, normalize ou reenquadre no Aseprite, preservando as proporções. Guarde a referência, o prompt, a seed e os parâmetros dos estudos aproveitados.
- Examine o resultado original e o processado com `view_sprite`, em escala nativa e ampliada. Se a geração mantiver o erro, faça o retoque no Aseprite e valide os pixels em vez de reaplicar o mesmo prompt.
- Aprove as poses estáticas antes de animar. Na caminhada do bárbaro, use quatro quadros de 120 ms por direção em células de 20 × 20 px. Confira a troca de apoio, o pivô, a linha dos pés e a transição do último quadro para o primeiro.
- Mantenha uma versão de trabalho por peça em `outputs/` e edite o mesmo `.aseprite`. Use PNGs temporários quando o modelo exigir e remova os que não precisarem ser guardados para reproduzir um resultado.

## Primeira versão da Coragem em 8-bit

- A primeira versão foi reconstruída no Aseprite a partir da pose do estudo de gesto.
- Estudo escolhido no Pixel Art XL com `generate_from_reference` e referência `neuronio-game/minions/coragem.png`. Seed `61732`, amostrador LCM, 8 passos, guidance 1.5, força LoRA 1, força de referência 0.3, saída 32 × 48 px com transparência, geração nativa 512 × 768 px em CUDA. A imagem original está em `outputs/barbaro-coragem/amostras/estudo-gesto.original.png`.
- Paleta do estudo e da peça final com `#251C21 #563037 #A44632 #E27526 #F6AE4A #FFDB75 #FFE6B2 #56C5CB`.
- Prompt registrado abaixo.

  `Strict front view. Original compact heroic barbarian guardian embodying courage, full body, centered, one clenched forearm raised in a protective gesture. Orange and gold costume, single cyan bracer, dark beard, determined eyes, 8-bit game sprite, large flat pixel clusters, clean dark outline, light from upper left, plain background.`

- Negative prompt registrado abaixo.

  `side view, rear view, landscape, scenery, text, weapons, multiple characters, gradients, dithering, antialiasing, detached parts, cropped feet`

## Versão compacta da Coragem em 8-bit

- A versão compacta introduziu as proporções de 29 px de altura em uma célula de 32 × 40 px.
- Os exemplos `exemples/warrior-1.jpg` e `exemples/warriors-2.png` orientaram o contorno e as proporções. Entre os dois estudos do Pixel Art XL, o de cabeça arredondada orientou o volume do cabelo e o recorte da barba. A proporção compacta, a ombreira única e a braçadeira foram desenhadas no Aseprite.
- Estudo escolhido com `generate_sprite`, sem imagem condicionante, seed `63501`, LCM, 8 passos, guidance 1.5, força LoRA 1 e transparência. Saída de 32 × 48 px, geração nativa de 512 × 768 px em CUDA. O original está em `outputs/barbaro-coragem/amostras/compacto-redonda.original.png`.
- Prompt usado para o estudo de cabeça arredondada.

  `One centered full-body 8-bit sprite on solid white. Near frontal compact orange barbarian, large rounded head, swept short crest, dark tapered beard, single leather pauldron, cyan wristband, short staggered boots, bold flat pixel clusters.`

- Negative prompt usado nos dois estudos.

  `sheet, duplicates, separated objects, long legs, square head, gradients, floor shadow`

## Versão simétrica da Coragem em 8-bit

- A primeira versão simétrica usou células de 32 × 40 px, com braços livres de ombreiras e os pés na mesma altura.
- As duas poses usam cinco cores opacas, `#251C21 #563037 #E27526 #F6AE4A #FFDB75`, e transparência binária. O rosto e a barba distinguem a frente da nuca e do dorso.

## Versão em 20 × 20 px

- A versão desenhada manualmente em 20 × 20 px tinha duas poses estáticas. A figura ocupava 16 × 18 px em cada célula.
- A revisão de contorno usa quatro cores opacas. Cabelo curto e barba usam marrom escuro, e os olhos aparecem no mesmo bloco claro de pele. Os espaços entre braços e tronco e entre as botas deixam a pose legível a 1×. Cada pose é simétrica em torno do eixo central.

## Versão gerada pelo Pixel Art XL

- O arquivo atual `outputs/barbaro-coragem/coragem.aseprite` contém duas poses geradas pelo modelo. Em cada original, foi selecionada uma figura, removido o fundo, normalizada a grade a 10 × 18 px e espelhada a metade esquerda. A paleta final é `#251C21 #563037 #E27526 #F6AE4A`. O Aseprite reuniu os PNGs processados em duas células de 20 × 20 px.
- As gerações foram feitas com `generate_sprite`, sem imagem condicionante, LCM, 8 passos, guidance 1.5, CUDA, 768 × 768 px nativos e saída a 32 × 32 px. Os originais selecionados estão em `outputs/barbaro-coragem/amostras/`.
- Frente de `xl-frente-compacta.original.png`, seed `50761`, LoRA 1. Recorte `(55, 35, 290, 418)`.

  Prompt `One single tiny chibi barbarian, strict frontal view. Oversized round head, short brown hair, dark beard, two visible eyes, bare chest, brown kilt and boots, very short legs. Four flat colors, bold dark outline, plain white background.`

  Negative prompt `multiple characters, sheet, different views, side view, realistic, gradients, floor shadow, bird, helmet`

- Costas de `xl-traseira.original.png`, seed `71256`, LoRA 1.1. Recorte `(212, 20, 540, 722)`.

  Prompt `STRICT REAR VIEW, facing directly away from camera, viewer sees the BACK of the head. Single full-body chibi barbarian, brown hair at nape, bare back and arms, brown kilt, short boots, four flat colors, retro pixel art, solid white.`

  Negative prompt `front view, face, eyes, mouth, nose, beard visible, chest, belly, profile, multiple characters, armor, weapons`
