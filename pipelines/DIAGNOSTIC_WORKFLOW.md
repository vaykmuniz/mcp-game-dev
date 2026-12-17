# Fluxo experimental de qualidade artística 128×128

Este fluxo usa `examples/profiles/diagnostic-benchmark-128.json` como ponto de partida isolado. O perfil `neuronio` continua sem alterações. O tamanho de saída do benchmark é 128×128; a escala em jogo fica a cargo do Godot.

## Referência positiva comprovada

O manifesto `outputs/benchmark-pixeloe/manifest.json` registra SDXL Base e Pixel Art XL nas revisões fixas, perfil `neuronio`, canvas de difusão 1024×1024, saída 128×128, 40 passos, CFG 5.5, Euler, Pixel Art XL LoRA 1.1, transparência ativada e seeds 19437–19441. A prompt de personagem descreve um guerreiro laranja/amarelo de acentos vermelhos, corpo inteiro em três quartos, centralizado, margens brancas, contorno seletivo, sombreamento em blocos e clusters contíguos. Negativos incluem cenário, sprite sheet e múltiplos sujeitos.

A = geração LoRA + redução nearest. B = geração LoRA + PixelOE. Ambas compartilham o mesmo original bruto por seed. PixelOE 1.0.0 foi executado em CPU, `mode=contrast`, `pixel_size=8`, `thickness=3`, sem quantização própria; o workflow mapeou depois a paleta da referência. Use A/B 128×128 como alvo de clusters, contorno, paleta e sombreamento, não como modelo de composição: os A/B inspecionados mostram fragmentos de múltiplos personagens e cortes nas bordas. A geração de produção desejada deve conter um sujeito único centralizado. Não copie a personagem da referência ao transferir estilo para outros sujeitos.

## Matriz inicial recomendada

Execute uma chamada por vez e mantenha seed e prompt fixos. Use uma referência de estilo aprovada sem exigir identidade de personagem.

1. Baseline: LoRA 1.1, Euler, CFG 5.5, 40 steps, 1024 nativo, sem IP-Adapter, saída 128×128.
2. Isolar LoRA: repetir com LoRA 0.8; manter o baseline em todo o restante.
3. Isolar sampler: retornar LoRA 1.1 e comparar Euler com DPM++ 2M Karras somente se o engine/servidor oferecer esse sampler. A interface atual `pixel_art_xl/engine.py` oferece Euler e LCM; DPM++ ainda precisa de implementação experimental explícita e não foi validado.
4. Isolar composição de referência: usar a melhor arte 128×128 do benchmark preparada em cópias nativas e nearest-neighbor 4×, IP-Adapter em força baixa e média; inspecionar os inputs exatos do encoder. A geração deve manter outro personagem/conceito para medir transferência de estilo, não cópia.
5. Aplicar nearest e PixelOE à mesma saída bruta e à mesma máscara de alfa. Avaliar também remoção do fundo como etapa separada, com os originais preservados.

## Revisão e rejeição

Revise a 1×, em checkerboard e em nearest-neighbor ampliado. Sinalize para rejeição, preservando a imagem e a razão, se houver mais de um sujeito, silhueta cortada, baixo contraste, ocupação inadequada, perda do contorno, ruído/dithering excessivo ou recortes causados pela remoção de fundo. Não faça reparo automático silencioso.

Registre artefatos, checksums, seed, prompts positivos e negativos, revisões dos modelos, sampler/scheduler, LoRA, CFG, steps, resolução nativa e final, referências e preprocessamento, máscara/fundo e avaliação visual humana. Métricas automatizadas servem para triagem, não para classificar arte.
