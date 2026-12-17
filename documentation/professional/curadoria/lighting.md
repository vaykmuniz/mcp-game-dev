# Pixel Art Lighting - Guia da Curadoria Profissional

Princípios de iluminação e sombreamento para sprites profissionais.

## Princípios Essenciais

### Direção Única Consistente

1. **Luz Vinda do Lado Superior**
   - Padrão: Top-left ou Top-right (30-45°)
   - Sombreamento natural de cima para baixo
   - Refleitos consistentes em superfícies brilhantes

2. **Sombras Projetadas**
   - Objetos sólidos projetam sombra no chão/substrato
   - Direção da sombra = direção da luz (inversas)
   - Comprimento da sombra indica distância à fonte

3. **Gradientes Sutis**
   - 3-stop gradiente: highlights (claro), midtones, shadows (escuro)
   - Transição suave entre tons
   - Evite "hard edges" a menos que intencional

### Critérios de Score (0-10)

```python
lighting_score = {
    "perfect": "Gradientes suaves, sombras projetadas consistentes, luz única",
    "excellent": "Luz identificável, sombras presentes em elementos principais",  
    "good": "Iluminação base legível, alguns detalhes claros",
    "review": "Sombras ambíguas ou luz inconsistente",
    "poor": "Flat design sem indicadores de fonte de luz"
}
```

## Exercícios de Treinamento

1. **Luz Vária** - Gere 4 sprites com a mesma forma, luz top-left vs top-right vs bottom-left vs none
2. **Gradiente Manual** - Crie manualmente gradiente em círculo para treinar olhos
3. **Remove Shadow** - Remova sombras projetadas, silhueta muda?

## Aplicação aos Sprites Profissionais

- **Personagens**: Luz consistente entre animações (idle, run, attack)
- **Criaturas**: Elementos espinhentos têm sombra oposta à iluminação
- **Enemigos**: Corpos principais bem iluminados + detalhes sombreados

## Referências Técnicas

- "Lighting in Pixel Art" - Lospec tutorial completo sobre técnicas
- Estudo de sprites de jogos retro com análise reversa de lighting

