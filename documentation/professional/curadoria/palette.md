# Pixel Art Palette - Guia da Curadoria Profissional

Princípios de paleta e teoria das cores para sprites profissionais.

## Princípios Essenciais

### Escolha de Paleta Reduzida

1. **Limites Recomendados**
   - 16 cores: Estilo retrô, training rápido SDXL
   - 32 cores: Equilíbrio entre estilo e qualidade
   - Evite paletas >50 para eficiência de treinamento

2. **Harmonia Cromática**
   - Cores análogas ou complementares funcionam melhor
   - Avoid contrast excessivo (except para highlights/shadows)
   - Mantém coerência com o tema visual do jogo

3. **Funcionalidade**
   - Diferencie personagem/enemigo por tonalidade de fundo
   - Use 1-2 tons claros para destaques (olhos, acenos)
   - Cor secundária = cor de sombra consistente

### Critérios de Score (0-10)

```python
palette_score = {
    "perfect": "Paleta harmoniosa, cores análogas/complementares equilibradas",
    "excellent": "Cores funcionais, escala adequada, sem tons estranhos",  
    "good": "Escala coerente com pequenas anomalias (até 3%)",
    "review": "Paletas misturadas ou dominantes inconsistentes",
    "poor": "Cores incoerentes, falta de harmonia visual"
}
```

## Exercícios de Treinamento

1. **Quantize Test** - Reduza para 8 cores, sprites ainda legíveis?
2. **Remove Dominante** - Remova cor principal, contraste mantido?
3. **Análise de Distância** - Meda Euclidean distance entre todos pixels

## Aplicação aos Sprites Profissionais

- **Personagens**: Paleta consistente entre poses animadas
- **Criaturas**: Cores que diferenciam da natureza sem ser agressivo demais  
- **Enemigos**: Diferenciação cromática clara de aliados/heróis

## Referências Técnicas

- "Retro Color Guide" - Métodos para paletas reduzidas
- Pixie sobre quantization e color matching

