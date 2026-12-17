# Pixel Clusters - Guia da Curadoria Profissional

Princípios de agrupamento de cores para sprites profissionais.

## Princípios Essenciais

### Definição de Cluster

1. **Cores Ajustadas**
   - Pixel adjacentes devem ter tons harmoniosos
   - Transições graduais, não abruptas (a menos que estilizado)
   - 3-4 cores por "object" é ideal para treinamento eficiente

2. **Formação Organizada**
   - Grupos de cores representam volumes/matérias distintas
   - Não misturar tons acidentais nas bordas objetivas
   - Evite "fuga de pixels" (escuros espalhados aleatoriamente)

3. **Escala e Proporção**
   - Cluster pequeno = 5-10 pixels do mesmo tom
   - Cluster médio = 20-50 pixels
   - Cluster grande = corpo/matéria principal

### Critérios de Score (0-10)

```python
clusters_score = {
    "perfect": "Agrupamentos óbvios, transições suaves, escala consistente",
    "excellent": "Formação clara, sem tons isolados aleatórios",  
    "good": "Clusters visíveis com poucas exceções (até 5%)",
    "review": "Transições imperfeitas ou pixels espalhados",
    "poor": "Cores desorganizadas, clusters incoerentes"
}
```

## Exercícios de Treinamento

1. **Cluster Clean** - Remova todos pixels fora do cluster principal, restam?
2. **Ajuste Gradiente** - Aplique gradiente suave entre cores adjacentes
3. **Análise por Faixa** - Gere histograma de cores, identifique tons espalhados

## Aplicação aos Sprites Profissionais

- **Personagens**: Corpo (tons médios), cabelo (tons claros), roupas (tons escuros)
- **Criaturas**: Texturas escalonadas, olhos destacados com contraste alto
- **Enemigos**: Materiais distintos bem agrupados, sem tons confusos

## Referências Técnicas

- "Pixel Cluster Guide" - Best practices para paletas reduzidas
- Lospec sobre color quantization e cluster analysis

