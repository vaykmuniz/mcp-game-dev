# Adaptive Color Ramps + Spatial Pixel Clustering

O acabamento experimental aplica famílias cromáticas locais em OKLab e depois consolida clusters por conectividade espacial. A saída-alvo segue em 64×64. A validação estética permanece pendente; limites de cores e métricas não substituem revisão visual.

## Perfis

| Perfil | Rampas pretendidas | Orçamento alvo | Uso |
| --- | --- | --- | --- |
| Strict | 2–3 tons por família (implementação usa 3 quando há dados) | 6–8 cores | Gráfico e restritivo |
| Classic | 3 tons por família | 8–12 cores | Padrão equilibrado |
| Detailed | 3–4 tons por família | até 16 cores | Manter detalhes de materiais |

O agrupamento usa frequências de pixels opacos, centros de famílias distribuídos por matiz e refinados em OKLab, e quantis de luminosidade para sombra/base/luz. As rampas impõem ordem de luminosidade e separação mínima. Os pixels transparentes são excluídos da paleta. Não há dithering ou antialiasing.

Após o mapeamento cromático, Spatial Pixel Clustering encontra componentes 4-conectados de cores exatas. Ele mede distâncias em OKLab e só pode unir pequenos clusters interiores quando há concordância local suficiente; pixels de contorno e pequenos detalhes na silhueta são protegidos. A etapa registra clusters, pixels isolados e tamanho médio.

## Fundo e contaminação de Coragem

Fundos opacos uniformes são removidos pela conectividade a partir da borda antes da extração da paleta, com tolerância OKLab. Para fundos complexos, use `alpha_mask`; não estime fundo por uma cor que também possa existir no personagem. Com alpha explícito, RGB de pixels transparentes não participa das rampas.

A imagem `outputs/coragem-spirit-portrait-v3.original.png` investigada anteriormente é uma cena 512×768 com fundos variados, não um sprite isolado, e não tem máscara confiável. A folha `outputs/art-refresh/coragem_sheet_alpha.png` é uma folha de poses com contorno verde, não uma máscara correspondente. A cena foi retirada do benchmark. O estudo atual usa `exemples/game-assets/neuronio-game/minions/coragem.png`, com alpha explícito. A inversa OKLab→sRGB foi corrigida e validada por round-trip; esse erro anterior explicava a saída magenta artificial. Pixels transparentes permanecem fora da paleta.

## Benchmark sem inferência

Execute:

```bash
.pixel-workspace/pixel-art-xl-venv/bin/python -m pipelines.benchmark_adaptive_ramps
```

O lote usa cinco sprites existentes de `exemples/game-assets/neuronio-game/` e cria 15 variantes dos três perfis. As galerias nativas e 8× nearest-neighbor ficam em `outputs/adaptive-color-ramps-spatial/galleries/`; `report.json` registra hashes, famílias/rampas, distância OKLab entre tons, isolados, contagem e tamanho médio dos clusters, alfa e diagnóstico magenta.

As métricas não garantem aparência profissional. A inspeção atual encontrou perda de identidade cromática em algumas variantes de Coragem e de Sabedoria, especialmente nos perfis mais restritivos. Não promova um resultado como validado sem rever tons de materiais, silhueta, contornos e detalhes intencionais no tamanho nativo e em ampliação nearest.

## Integração MCP

`experimental_artistic_finish` aceita `profile` (`strict`, `classic`, `detailed`), orçamento opcional e `alpha_mask`; por padrão, o budget segue o perfil. Retorna métricas junto ao caminho de saída. O benchmark e referências usam `exemples/game-assets/neuronio-game/`; o processamento gera cópias em `outputs/` e mantém os assets originais. Registre seed, prompt, máscara e parâmetros da geração de origem separadamente.
