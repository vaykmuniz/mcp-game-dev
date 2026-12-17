# Pixel Art Volume - Guia da Curadoria Profissional (Saint11 Principles)

Baseado em: https://twitter.com/Saint_11/status/1796389456294190852  
Resumo para uso ético no desenvolvimento de sprites.

## Fundamentos do Volume em Pixel Art

### Princípios Essenciais

**1. Camadas e Profundidade**
- Objetos com 3 volume devem ter camadas visíveis: frente, meio-frente, fundo
- Use gradientes sutis para indicar sobreposição entre elementos
- Sombra abaixo de objetos que projetam sombra = indica "volume" sobre superfície

**2. Iluminação e Sombreamento**
- Luz única é preferível a múltiplas direções conflitantes
- Sombras consistentes em todos os sprites melhoram leitura
- Gradiente 3-stop: destaque, meio, sombra para objetos tridimensionais

**3. Forma e Proporção**
- Silhueta define volume antes da textura/cor
- Círculos e esferas usam gradiente radial (escuro→claro→escuro)
- Cilindros têm um lado escuro, outros dois médios

## Score de Volume (0-10)

```python
volume_score = {
    "perfect": "Camadas claras, sombras coerentes, gradientes suaves",
    "excellent": "Sombras presentes, base sólida, iluminação consistente",  
    "good": "Forma visível sem profundidade complexa",
    "review": "Silhueta legível, volume ambíguo em detalhes finos",
    "poor": "Flat design sem indicações de profundidade"
}
```

## Exercícios de Treinamento

1. **Esfera básica**: Círculo com gradiente radial (escuro nas extremidades)
2. **Cubo 3D**: 6 faces distintas, iluminação vinda de cima/direita
3. **Cilindro**: Curvas claras na luz, escuras nas bordadas laterais

## Aplicação aos Sprites Profissionais

- **Personagens**: Cabeça (esfera), corpo (cilindros/bolos), membros
- **Criaturas**: Pés e garras projetam sombras = volume sólido
- **Monstros**: Elementos pontiagudos têm face oposta iluminada

## Referências Técnicas

- ArtStation "Saint 11 Pixel Art Tutorial" - Análise completa do método
- OGA sprites com "shadow underneath" para treino de volume

