# Pixel Art XL e Aseprite

O Pixel Art XL gera e modifica sprites localmente no WSL2. O Aseprite Steam, chamado pelo MCP nativo, edita pixels, paletas, layers e frames e salva os arquivos finais. Os dois serviços usam `game-assets/` como raiz dos caminhos. O servidor de geração escuta em `http://127.0.0.1:8766/mcp`. O Aseprite usa `http://127.0.0.1:8765/mcp`.

## Instalação e inicialização

Use Ubuntu no WSL2 com `uv`. Para CUDA, instale no Windows um driver NVIDIA com suporte ao WSL. Confirme o acesso com `/usr/lib/wsl/lib/nvidia-smi` dentro do Ubuntu. Reserve cerca de 11 GiB para os modelos e espaço adicional para Python, PyTorch e caches.

```bash
mise run setup
mise run up
mise run down
```

`mise run setup`, `mise run up` e `mise run down` gerenciam juntos o Pixel Art XL e o Stable Audio. Cada comando tenta executar a ação nos dois serviços e retorna erro se alguma etapa falhar. O `up` também inicia o MCP nativo do Aseprite, verifica as ferramentas e confirma a disponibilidade offline dos pesos de áudio. O Aseprite usa o ambiente em `aseprite-mcp/.venv` e grava o log em `.pixel-workspace/aseprite-mcp.log`. Para verificar os serviços de imagem, use `mise run status -- --aseprite` ou `mise run test`. `mise run validate-art` roda a validação artística. A instalação completa inclui os pesos de referência. `./install.sh --core` instala a geração, img2img e inpainting. `./install.sh --reference-only` acrescenta o IP-Adapter a uma instalação existente.

`./start.sh --foreground` permite acompanhar o processo no terminal. No modo em segundo plano, o log fica em `.pixel-workspace/pixel-art-xl.log` e `./stop.sh` encerra somente esse serviço. Se o Aseprite estiver parado, inicialize-o com o ambiente nativo existente.

```bash
cd aseprite-mcp
ASEPRITE_MCP_ASSET_DIR="$PWD/../game-assets" ASEPRITE_MCP_HOST=127.0.0.1 \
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

### Migração do Pixie

O servidor anterior selecionava checkpoints Pixie de 16 ou 32 pixels em Linux, usava um CLIP próprio e retornava um PNG indexado em `game-assets/generated/` com a seed. A integração atual conserva o diretório compartilhado, os caminhos relativos e a interface textual com seeds. O código original, os checkpoints, o ambiente Python antigo e os sprites continuam em disco para comparação. Os antigos scripts de instalação e de execução do Pixie encerram com uma mensagem de migração.

## Áudio local

O MCP de áudio sintetiza efeitos e trilhas procedurais com timbres retrô de 16 bits. Não baixa pesos nem exige autenticação. `mise run setup`, `mise run up` e `mise run down` gerenciam o áudio junto com Pixel Art XL e Aseprite. O ambiente fica em `.pixel-workspace/stable-audio-venv`, e a geração é feita pelas ferramentas do MCP em `127.0.0.1:8767/mcp`.

```bash
mise run up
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

Por exemplo, envie `{"prompt":"full-body knight in vivid orange armor","profile":"medieval","width":32,"height":32,"count":4}` a `generate_variations`. Com a mesma seed e configuração, as dimensões 32×32 e 64×64 quadradas usam a mesma tela SDXL. O mesmo original pode alimentar as duas resoluções finais.

### Perfis de projeto

Copie `profiles/medieval.json` e escolha um nome de perfil. Configure `palette`, `width`, `height`, `perspective`, `lighting`, `proportions`, `reference_images`, `prompt`, `negative_prompt`, `lora_strength`, `reference_strength` e `seeds`. Guarde as referências e paletas em `game-assets/`. O prefixo `outputs/` aponta para a pasta física de saída na raiz, e `game-assets/outputs` é o link de compatibilidade para o Aseprite.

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

O perfil `profiles/neuronio-identity.json` documenta a coleção selecionada em `game-assets/neuronio-game` e cinco arquivos de personagens na raiz. O inventário separa candidatos PNG pequenos de imagens grandes e documentos Aseprite; documentos são inventariados por cabeçalho, mas seus quadros precisam ser exportados e revisados no Aseprite antes de serem usados como referência. Imagens de folhas não são recortadas automaticamente. O perfil `neuronio` é compatível com as ferramentas antigas.

Use `analyze_sprite_collection` para inspecionar o inventário e `find_sprite_references` para selecionar candidatos por categoria (`character`, `creature`, `building`, `boss`, `icon`, `environment` ou `narrative`). `extract_sprite_palette` mede as cores opacas das referências. `generate_style_consistent_sprite` escolhe referências por categoria ou aceita caminhos PNG explícitos; `generate_sprite_from_reference` aceita referências explícitas; `generate_sprite_variations` usa img2img com o personagem de origem. Os resultados registram referências, paleta, prompts, seed e parâmetros. O modo padrão usa o IP-Adapter local e informa erro se os pesos não estiverem instalados. `mode="img2img"` exige `source` e usa as referências para paleta e direção textual; para manter a pose, ajuste `strength`.

`pixel_perfect_downscale` oferece `nearest`, `dominant` e `grid`, opcionalmente com remoção de fundo e limpeza de pixels isolados. `apply_sprite_palette` aplica cores exatas; `validate_sprite` mede dimensões, alfa, cores, margens e pixels isolados; `compare_sprite_variations` cria uma folha de inspeção. Avalie silhueta, perspectiva e detalhes visualmente: essas métricas não garantem qualidade artística. A limpeza pode apagar detalhes intencionais e fica desligada por padrão.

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

Instale a dependência com `mise run setup -- --core` e reinicie o MCP com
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
os originais do SDXL, os resultados e as verificações. Para trocar os modelos
artísticos, passe `--character` e `--creature` com caminhos relativos a
`game-assets/` e selecione um novo diretório com `--out`.
# mcp-audio-and-pixel-art
