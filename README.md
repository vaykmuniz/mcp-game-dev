# Pixel Art XL e Aseprite

Este repositório reúne integrações e ferramentas para criação de assets de jogos. Ele incorpora trabalho baseado nestes projetos upstream:

- [Aseprite MCP](https://github.com/diivi/aseprite-mcp), integrado em `aseprite-mcp/`.
- [Pixie](https://github.com/EmilioSchwaiger/Pixie), mantido em `pixie/`.
- [Stable Audio 3](https://github.com/Stability-AI/stable-audio-3), incluído em `stable-audio-3/`.

As alterações e integrações específicas deste workspace estão documentadas neste README e em [PIXEL_ART.md](PIXEL_ART.md). Consulte as licenças e avisos de cada projeto nos respectivos diretórios.

O Pixel Art XL gera e modifica sprites localmente no WSL2. O Aseprite Steam, chamado pelo MCP nativo, edita pixels, paletas, layers e frames e salva os arquivos finais. Os dois serviços usam `exemples/game-assets/` como raiz dos caminhos. O servidor de geração escuta em `http://127.0.0.1:8766/mcp`. O Aseprite usa `http://127.0.0.1:8765/mcp`.

## Instalação e inicialização

Use Ubuntu no WSL2 com `uv`. Para CUDA, instale no Windows um driver NVIDIA com suporte ao WSL. Confirme o acesso com `/usr/lib/wsl/lib/nvidia-smi` dentro do Ubuntu. Reserve cerca de 11 GiB para os modelos e espaço adicional para Python, PyTorch e caches. Cada MCP tem tarefas `setup:*`, `start:*` e `down:*`; Pixel Art XL, Aseprite e Stable Audio rodam como serviços locais no WSL. Pixelbolt usa stdio e fica ativo enquanto o cliente MCP (como o Codex) mantiver a sessão aberta. O setup do Docker em `aseprite-mcp/` é uma opção separada.

```bash
mise run setup:pixel-art-xl
mise run setup:aseprite
mise run setup:stable-audio
mise run setup:pixelbolt

mise run start:pixel-art-xl
mise run start:aseprite
mise run start:stable-audio
# Pixelbolt inicia em foreground; Ctrl-C encerra esta sessão stdio.
mise run start:pixelbolt

mise run down:pixel-art-xl
mise run down:aseprite
mise run down:stable-audio
mise run down:pixelbolt
```

Cada tarefa atua em um MCP. Aseprite usa `aseprite-mcp/.venv` e grava o log em `.pixel-workspace/aseprite-mcp.log`; `down:aseprite` encerra apenas o processo iniciado pelo launcher deste workspace. `down:pixelbolt` explica que o processo stdio pertence ao cliente, sem encerrar outras sessões. Para checar os MCPs existentes, use `mise run status` ou `mise run test`. `mise run validate-art` roda a validação artística. A instalação completa do Pixel Art XL inclui os pesos de referência; `mise run setup:pixel-art-xl -- --core` instala geração, img2img e inpainting, e `./install.sh --reference-only` acrescenta o IP-Adapter a uma instalação existente.

`./start.sh --foreground` permite acompanhar o processo no terminal. No modo em segundo plano, o log fica em `.pixel-workspace/pixel-art-xl.log` e `./stop.sh` encerra somente esse serviço. Se o Aseprite estiver parado, inicialize-o com o ambiente nativo existente.

```bash
cd aseprite-mcp
ASEPRITE_MCP_ASSET_DIR="$PWD/../exemples/game-assets" ASEPRITE_MCP_HOST=127.0.0.1 \
  MCP_TRANSPORT=streamable-http .venv/bin/python -m aseprite_mcp
```

### Codex

Em uma máquina que ainda tenha a integração antiga, faça a migração uma vez. Preserve o registro existente do Aseprite.

```bash
codex mcp remove pixie
codex mcp add pixel-art-xl --url http://127.0.0.1:8766/mcp
codex mcp list
```

Reabra o Codex e execute `/mcp`. Se uma chamada exceder o tempo limite do cliente, abra a sessão com `codex -c mcp_servers.pixel-art-xl.tool_timeout_sec=1200`. O fluxo normal mantém os pesos pré-treinados na máquina e usa a rede durante a instalação.

### Pixelbolt

Pixelbolt é um MCP local oficial via stdio, sem serviço HTTP, GPU, chave ou dependências de runtime. `mise run setup:pixelbolt` instala a versão npm fixada em `.pixel-workspace/pixelbolt`; `mise run update:pixelbolt` atualiza para a mais recente. Aponte o Codex para o launcher do projeto:

```bash
codex mcp add pixelbolt -- bash "$PWD/scripts/pixelbolt.sh" mcp
codex mcp list
```

As saídas do MCP são gravadas em `outputs/pixelbolt/` e as referências são lidas de `game-assets/`. Reinicie/reabra a sessão do Codex depois do registro. `mise run check:pixelbolt` verifica o CLI local sem renderizar; a lista de ferramentas (`pixel_help`, `pixel_compile`, `pixel_render`, `pixel_inspect`, entre outras) fica disponível pela sessão MCP.

`mise run validate:pixelbolt` compila e renderiza localmente o efeito procedural `dust-puff` com seed 19437, gera PNG/GIF/atlas/metadados e checa os artefatos, inclusive alpha binário e paleta compartilhada. Ele renderiza duas vezes e compara os PNGs byte a byte. É gratuito e determinístico. A saída padrão é `outputs/pixelbolt/validation-effect-smoke/` e é preservada; para validar em outra pasta, use `PIXELBOLT_VALIDATION_DIR=outputs/pixelbolt/validation-2 mise run validate:pixelbolt`. Pixelbolt também exporta quadros PNG, APNG, atlas e recursos Godot 4 SpriteFrames para receitas animadas. GIF serve apenas para pré-visualização, pois não preserva alpha binário nem temporização exata; use PNG/APNG/spritesheet no jogo.

Exemplos de solicitação:

- Pixelbolt: “Gere um efeito de impacto mágico de 32×32, 8 frames, paleta de 6 cores, alpha transparente, loop desligado e seed 19437; exporte PNG por frame, spritesheet, atlas JSON, GIF de preview e SpriteFrames Godot em `outputs/pixelbolt/impacto-azul/`.”
- Pixel Art XL: “Explore três conceitos estáticos de criatura 64×64 para a coleção Neurônio, com seed reproduzível e referência `game-assets/neuronio-game/enemy/ansiedade.png`.”

As skills de roteamento e efeitos ficam em `.agents/skills/asset-art-direction/` e `.agents/skills/pixelbolt-effects/` para descoberta pelo Codex; suas cópias de origem estão em `skills/`. Pixelbolt não importa Aseprite/GIF como fonte editável (sua importação usa PNG); use Aseprite para esses formatos. Os tipos de efeitos e controles disponíveis dependem da receita/source, então FPS, direção, duração e loop devem seguir os campos suportados por cada tipo.

### Migração do Pixie

O servidor anterior selecionava checkpoints Pixie de 16 ou 32 pixels em Linux, usava um CLIP próprio e retornava um PNG indexado em `exemples/game-assets/generated/` com a seed. A integração atual conserva o diretório compartilhado, os caminhos relativos e a interface textual com seeds. O código original, os checkpoints, o ambiente Python antigo e os sprites continuam em disco para comparação. Os antigos scripts de instalação e de execução do Pixie encerram com uma mensagem de migração.

## Áudio local

O MCP de áudio sintetiza efeitos e trilhas procedurais com timbres retrô de 16 bits. Não baixa pesos nem exige autenticação. Use `mise run setup:stable-audio`, `mise run start:stable-audio` e `mise run down:stable-audio`. O ambiente fica em `.pixel-workspace/stable-audio-venv`, e a geração é feita pelas ferramentas do MCP em `127.0.0.1:8767/mcp`.

```bash
mise run start:stable-audio
```

Cada chamada grava WAV PCM16, Ogg Vorbis e um manifesto JSON em um subdiretório próprio. Efeitos são mono a 32 kHz. Trilhas são estéreo a 32 kHz, geradas como loops por preset, andamento e compassos.

O MCP de áudio usa FastMCP com Streamable HTTP em `127.0.0.1:8767/mcp`. A ferramenta `generate_audio` aceita `kind` (`sfx` ou `music`), `preset`, `seed` e `variations`. Para trilhas, informe também `bpm` e `bars`. A ferramenta grava em `outputs/`. O log fica em `.pixel-workspace/stable-audio.log`.

```bash
codex mcp add stable-audio --url http://127.0.0.1:8767/mcp
codex mcp list
```

Reabra o Codex e use `/mcp` para encontrar `check_audio` e `generate_audio`. Para chamadas longas, inicie o Codex com `codex -c mcp_servers.stable-audio.tool_timeout_sec=1800`.


## Produção de sprites

1. Use `generate_variations` com um perfil do projeto. O número padrão é quatro. Use um prompt com sujeito, pose, enquadramento, materiais e os elementos que devem permanecer legíveis.
2. Abra as alternativas com `view_sprite`. Compare o original e a versão final com zoom inteiro. Selecione pela silhueta, pela perspectiva e pelos clusters na resolução de entrega. Os sprites processados já vêm com grade regular e paleta. Use `normalize_pixel_grid`, `apply_palette` e `remove_background` para experimentar outros ajustes a partir do original.
3. Envie o `path` do PNG processado para `aseprite.copy_sprite`, com um novo `output_filename` terminado em `.aseprite`. Caso o PNG seja parte de uma sequência numerada, importe uma cópia com um nome sem número no final para abrir só aquela alternativa.
4. No Aseprite MCP, faça os retoques de pixels, layers e frames necessários. Use `aseprite.view_sprite` para conferir o arquivo editável e `aseprite.export_sprite` para escrever o PNG final.

Na interface `workflow-ui`, o fluxo **Spritesheet do personagem** agora reúne as quatro poses (caminhada/acting, frente/costas) em uma única ação. Cada pose usa o mesmo sprite base, prompt de identidade e dimensões; a força img2img é definida explicitamente como 0.72 para permitir mudança visível de pose. Os quatro quadros são então montados pelo Aseprite MCP em uma spritesheet. Se uma pose ainda sair igual à referência, aumente a força para aquele quadro ou reforce no prompt o movimento dos braços e pernas e a orientação do corpo.

As dimensões de geração final são 16, 32, 48, 64 ou 128 pixels por eixo. Cada inferência salva a imagem na resolução nativa do modelo e um PNG processado. O pós-processamento mede saltos periódicos de cor nas duas direções para localizar a fase da grade, ajusta limites de células próximos à grade inferida e amostra cores representativas das células. As cores opacas são mapeadas pela distância perceptual em OKLab, sem dithering. O alfa dos sprites processados é binário. Os arquivos de saída usam nomes novos para proteger os assets existentes.

| Ferramenta | Uso |
| --- | --- |
| `generate_sprite` | Texto, negative prompt, dimensões, paleta, referência opcional, seed, steps, guidance, LoRA e nome do PNG. |
| `generate_variations` | Alternativas independentes. Uma seed explícita gera uma sequência reproduzível, com sufixos numerados quando há caminho de saída. |
| `edit_sprite` | Img2img a partir de `source`. Abaixe `strength` para manter mais do sprite original. |
| `edit_sprite_region` | Inpainting SDXL com máscara do mesmo tamanho. Use branco em uma máscara opaca ou alfa visível numa máscara transparente para marcar a seleção. O PNG final preserva o RGBA original fora da máscara. |
| `generate_from_reference` | IP-Adapter Plus ViT-H do SDXL. Aceita uma imagem explícita ou as imagens do perfil. `reference_strength` controla a influência da referência. |
| `normalize_pixel_grid` | Amostra a grade para as dimensões solicitadas. |
| `apply_palette` | Aceita lista de cores RGB em hex ou arquivo `.gpl` ou `.hex` exportado pelo Aseprite. |
| `remove_background` | Limpa fundo plano conectado à borda. Aceita cor e tolerância explícitas, e mantém transparência RGBA. |
| `view_sprite` | Retorna conteúdo MIME PNG e permite zoom inteiro com `scale`. |
| `get_model_info` | Mostra opções de hardware, modelos efetivamente carregados e memória do processo e da GPU. Os resultados de geração incluem duração de inferência e pico alocado pelo PyTorch. |
| `generate_artistic_sprite` | Perfil artístico com 64×64 padrão, composição triada e inferência nativa 1024×1024; mantém `nearest` como redução padrão. |
| `experimental_artistic_finish` | Acabamento Adaptive Color Ramps + Spatial Pixel Clustering em 64×64; perfis `strict`, `classic`, `detailed`, alpha mask e métricas em OKLab. |
| `list_generation_profiles` | Lista o perfil recomendado e os perfis legados sem substituí-los. |
| `screen_artistic_sprite` | Sinaliza dimensão, alfa, margens, ocupação, contraste e componentes para revisão. |

Por exemplo, envie `{"prompt":"full-body knight in vivid orange armor","profile":"medieval","width":32,"height":32,"count":4}` a `generate_variations`. Com a mesma seed e configuração, as dimensões 32×32 e 64×64 quadradas usam a mesma tela SDXL. O mesmo original pode alimentar as duas resoluções finais.

### Perfil artístico 64×64

Para personagens e criaturas, a skill usa `generate_artistic_sprite` com `profile="diagnostic-benchmark-128"`, que mantém o nome histórico e agora aplica 64×64 como dimensão final. A inferência nativa permanece em 1024×1024. O perfil usa transparência, Euler, 40 passos, guidance 5.5 e Pixel Art XL LoRA 1.1, com prompts para silhuetas legíveis e clusters coerentes, sem microtextura ou ruído. `reduction_method` mantém `nearest` como padrão; `pixeloe` e `contour` são alternativas comparativas e não se tornam padrão sem aprovação visual. É possível substituir largura/altura, passos, guidance, LoRA, sampler, paleta e referência. As resoluções 32×32 e 128×128 continuam disponíveis.

O acabamento artístico `experimental_artistic_finish` identifica famílias cromáticas por OKLab, cria rampas de sombra/base/luz e aplica Spatial Pixel Clustering em componentes conectados, protegendo contornos e detalhes junto à silhueta. Perfis `strict`, `classic` e `detailed` controlam orçamento e tons por família. Fundos conectados são removidos antes da paleta quando a imagem opaca tem matte uniforme; para fundo complexo, passe `alpha_mask`. Pixels transparentes são excluídos. Não há dithering ou antialiasing. O benchmark sem inferência usa sprites de `exemples/game-assets/neuronio-game/`; galerias e métricas ficam em `outputs/adaptive-color-ramps-spatial/`. Revisão estética humana continua necessária.

Resultados que falham na triagem são guardados em `outputs/diagnostics/artistic-candidates/` e não recebem caminho de publicação. Os aceitos são salvos em `outputs/`; a integração Aseprite trabalha em cópias `.aseprite` e exporta PNG/spritesheet em escala 1, mantendo cada quadro 128×128 para o Godot. Não reduza a arte para controlar seu tamanho visual no jogo.

`outputs/benchmark-pixeloe/` é referência de acabamento (clusters, contorno, sombreamento e paleta), não de composição: algumas folhas A/B contêm múltiplas figuras cortadas. Não use a folha diretamente como referência IP-Adapter. Examine os PNGs individuais em `exemples/game-assets/neuronio-game/` antes de selecionar uma referência de sujeito.

O perfil é candidato experimental. As ferramentas antigas e os perfis de produção permanecem disponíveis; a skill seleciona explicitamente o novo endpoint para personagens e criaturas, sem alterar os defaults das ferramentas legadas.

#### Executar e verificar a MCP atualizada

O benchmark requer resolução nativa 1024. Na GPU de 4 GiB, inicie com offload sequencial e VAE tiling:

```bash
PIXEL_ART_XL_DEVICE=cuda PIXEL_ART_XL_OFFLOAD=sequential PIXEL_ART_XL_NATIVE_RESOLUTION=1024 ./start.sh
```

`PIXEL_ART_XL_ATTENTION_SLICING=1` habilita slicing como opção de recuperação se offload sequencial e VAE tiling ainda atingirem OOM; isso pode reduzir a velocidade. Não reduza a resolução antes de verificar essas opções. Para reiniciar a instância do workspace, confirme primeiro que `.pixel-workspace/pixel-art-xl.pid` aponta para o serviço deste projeto; então pare essa instância e inicie-a novamente com o comando acima. Não encerre PID de outro serviço/agente.

Rode `./test.sh --aseprite` para confirmar os handshakes. O teste de aceitação usa três chamadas sequenciais reais à MCP Pixel Art XL, seguido de importação/preview/exportação pela MCP Aseprite:

```bash
.pixel-workspace/pixel-art-xl-venv/bin/python -m pipelines.artistic_mcp_acceptance --out outputs/diagnostics/artistic-mcp-e2e
```

No Codex oficial, registre os endpoints com `codex mcp add pixel-art-xl --url http://127.0.0.1:8766/mcp` e `codex mcp add aseprite --url http://127.0.0.1:8765/mcp`; confirme com `codex mcp list` e reabra a sessão para atualizar ferramentas. Em outra instalação local do Codex, repita esses registros no `config.toml` daquela instalação, ou use overrides por sessão: `codex -c 'mcp_servers.pixel-art-xl.url="http://127.0.0.1:8766/mcp"' -c 'mcp_servers.aseprite.url="http://127.0.0.1:8765/mcp"'`. As skills ficam em `.agents/skills/`; abra uma nova sessão depois de atualizá-las.

### Perfis de projeto

Copie `examples/profiles/medieval.json` e escolha um nome de perfil. Configure `palette`, `width`, `height`, `perspective`, `lighting`, `proportions`, `reference_images`, `prompt`, `negative_prompt`, `lora_strength`, `reference_strength` e `seeds`. Guarde as referências e paletas em `exemples/game-assets/`. O prefixo `outputs/` aponta para a pasta física de saída na raiz, e `exemples/game-assets/outputs` é o link de compatibilidade para o Aseprite.

O perfil controla a linguagem visual com texto, a composição por referência e as cores por paleta exata. IP-Adapter oferece semelhança visual aproximada. Use img2img com força baixa quando o desenho de origem deva manter a pose e proporções. A remoção de um fundo complexo pode exigir uma máscara ou retoque no Aseprite. Revise áreas internas fechadas, elementos claros junto às bordas e detalhes muito finos em 16 ou 32 pixels.

## Backend e memória

Diffusers compartilha UNet, VAE e encoders entre texto, img2img e o pipeline oficial de inpainting SDXL de quatro canais. Isso permite um único processo MCP, carregamento sob demanda e serialização das inferências. Avaliei o ComfyUI e o Pixelmon como referências. A fila, os fluxos por nós e o gerenciamento de VRAM do ComfyUI são interessantes para usuários que já trabalham com sua interface. A integração direta com Diffusers evita operar um segundo serviço, usa pipelines compatíveis e mantém a normalização e a inspeção no mesmo fluxo MCP. O Pixelmon serviu como referência para geração em resolução de difusão, paleta explícita e avaliação em folhas. [Diffusers AutoPipeline](https://huggingface.co/docs/diffusers/main/api/pipelines/auto_pipeline) · [Pixelmon, MIT](https://github.com/grymmjack/pixelmon) · [ComfyUI, GPL-3.0](https://github.com/Comfy-Org/ComfyUI)

| Componente | Licença no model card |
| --- | --- |
| [SDXL Base 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | CreativeML Open RAIL++-M |
| [Pixel Art XL](https://huggingface.co/nerijs/pixel-art-xl) | CreativeML Open RAIL-M |
| [VAE SDXL compatível com FP16](https://huggingface.co/madebyollin/sdxl-vae-fp16-fix) | MIT |
| [LCM-LoRA SDXL](https://huggingface.co/latent-consistency/lcm-lora-sdxl) | CreativeML Open RAIL++-M |
| [IP-Adapter Plus SDXL ViT-H](https://huggingface.co/h94/IP-Adapter) | Apache-2.0 |

A seleção automática usa FP16 em CUDA, SDPA do PyTorch e offload conforme a VRAM disponível na inicialização. O padrão na RTX 3050 de 4 GiB é offload sequencial com VAE em tiles e tela de 768 px. Use `sampler="lcm"` para gerar alternativas em oito passos ou Euler para um passe de 25 passos. Inpainting usa o UNet pré-treinado compatível e recompõe os pixels originais fora da máscara.

Consulte `.env.example` para selecionar CUDA ou CPU, ajustar offload, resolução nativa e threads. Se CUDA não estiver visível, o fallback usa CPU e pode levar vários minutos por sprite. Use `PIXEL_ART_XL_DEVICE=cuda` para exigir a GPU. Em caso de VRAM insuficiente, feche aplicações que utilizam GPU e experimente `PIXEL_ART_XL_NATIVE_RESOLUTION=640` ou `512` com offload sequencial. Se o PyTorch instalado for CPU-only em um WSL que reconhece a GPU, rode `PIXEL_ART_XL_TORCH_BACKEND=cu128 ./install.sh`. [Otimização de memória no Diffusers](https://huggingface.co/docs/diffusers/optimization/memory) · [IP-Adapter no Diffusers](https://huggingface.co/docs/diffusers/en/using-diffusers/ip_adapter)

## Validação

Veja o [relatório da validação local](pipelines/VALIDATION.md) com as folhas, medições e a seleção revisada.

Execute `./test.sh --art` para gerar quatro alternativas para guerreiro, mago, criatura, espada, árvore e construção. Cada alternativa guarda o original e duas versões finais, de 32×32 e 64×64. O relatório JSON guarda seeds, durações, memória e verificações de paleta e alfa. A folha `comparison.png` mostra todas as alternativas. Se houver PNGs do Pixie, `pixie.png` reúne os resultados legados. Use `--out outputs/nome` para iniciar outro lote e `--category guerreiro --smoke` para uma verificação rápida. `./test.sh --art --refine` reaplica o pós-processamento aos originais salvos. `./test.sh --integration` verifica img2img, máscara, referência, paletas e a importação e a exportação no Aseprite.

## Identidade visual Neurônio e referências

O perfil `examples/profiles/neuronio-identity.json` documenta a coleção selecionada em `exemples/game-assets/neuronio-game` e cinco arquivos de personagens na raiz. O inventário separa candidatos PNG pequenos de imagens grandes e documentos Aseprite; documentos são inventariados por cabeçalho, mas seus quadros precisam ser exportados e revisados no Aseprite antes de serem usados como referência. Imagens de folhas não são recortadas automaticamente. O perfil `neuronio` é compatível com as ferramentas antigas.

Use `analyze_sprite_collection` para inspecionar o inventário e `find_sprite_references` para selecionar candidatos por categoria (`character`, `creature`, `building`, `boss`, `icon`, `environment` ou `narrative`). `extract_sprite_palette` mede as cores opacas das referências. `generate_style_consistent_sprite` escolhe referências por categoria ou aceita caminhos PNG explícitos; `generate_sprite_from_reference` aceita referências explícitas; `generate_sprite_variations` usa img2img com o personagem de origem. Os resultados registram referências, paleta, prompts, seed e parâmetros. O modo padrão usa o IP-Adapter local e informa erro se os pesos não estiverem instalados. `mode="img2img"` exige `source` e usa as referências para paleta e direção textual; para manter a pose, ajuste `strength`.

`pixel_perfect_downscale` oferece `nearest`, `contour`, `dominant`, `grid` e `pixeloe`, opcionalmente com remoção de fundo e limpeza de pixels isolados. `contour` reduz por maioria de cores em cada célula e mantém o alfa amostrado por nearest; `apply_sprite_palette` aplica cores exatas; `validate_sprite` mede dimensões, alfa, cores, margens e pixels isolados; `compare_sprite_variations` cria uma folha de inspeção. Avalie silhueta, perspectiva e detalhes visualmente: essas métricas não garantem qualidade artística. A limpeza pode apagar detalhes intencionais e fica desligada por padrão.

Para um benchmark reproduzível, com o MCP atualizado em execução:

```bash
.pixel-workspace/pixel-art-xl-venv/bin/python -m pipelines.style_benchmark --out outputs/benchmark-neuronio --prompt 'compact brave warrior' --category character --seed 19437
```

O diretório precisa ser novo. O manifesto contém parâmetros, tempos, picos de VRAM, referências e caminhos para originais, reduções, paletas e ampliações. A comparação usa a mesma seed para uma e duas referências. O IP-Adapter precisa estar instalado; nenhum peso é baixado pelo benchmark.

Para preparar um dataset opcional, sem treinamento:

```bash
.pixel-workspace/pixel-art-xl-venv/bin/python -m pipelines.style_dataset --out outputs/dataset-neuronio
```

O dataset contém cópias de candidatos PNG, captions iniciais e proveniência; revise seleção, captions e direitos de uso antes de qualquer treinamento. Folhas e documentos Aseprite não são convertidos automaticamente.

### Comparar PixelOE e Nearest Neighbor

Instale a dependência com `mise run setup:pixel-art-xl -- --core` e reinicie o MCP com
`PIXEL_ART_XL_NATIVE_RESOLUTION=1024`. O PixelOE roda em CPU e mantém a VRAM disponível
para o SDXL. Em GPUs com 4 GB, inicie com `PIXEL_ART_XL_OFFLOAD=sequential`.

```bash
mise run benchmark-pixeloe -- --pilot
mise run benchmark-pixeloe
```

O piloto usa a primeira seed de cada tema. A execução completa reaproveita o
progresso e produz 160 PNGs finais em `outputs/benchmark-pixeloe/`. Abra
`comparison.html` para comparar a escala nativa e a ampliação de 4×. As folhas
PNG são agrupadas por tema e resolução. O manifesto registra os parâmetros,
os originais do SDXL, os resultados e as verificações. O acabamento usa uma
máscara comum para comparar Nearest Neighbor e PixelOE. Se a remoção de branco
deixar quase toda a imagem intacta, o benchmark também testa a cor das bordas.
Para trocar os modelos
artísticos, passe `--character` e `--creature` com caminhos relativos a
`exemples/game-assets/` e selecione um novo diretório com `--out`.
# mcp-audio-and-pixel-art
