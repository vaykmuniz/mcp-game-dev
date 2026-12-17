# Pixel Art Materials - Guia da Curadoria Profissional

Princípios de materiais e renderização de superfícies em sprites.

## Princípios Essenciais

### Definição de Material

1. **Tone Value Relationships**
   - Materiais diferentes = range de tons diferente
   - Metais: claros escuros + reflectivos
   - Madeira: tons médios com textura sutil
   - Couro: tons escuros, contrastes moderados

2. **Refleção e Brilho**
   - 1-2 destaques para specular highlights
   - Refleitos sutis em superfícies lisas
   - Evite reflexos excessivos (complica paleta)

3. **Textura Simplificada**
   - Granulação sutil com múltiplos tons adjacentes
   - Falhas/ruído como parte do material, não ruído digital
   - Bordas bem definidas para separação de materiais

### Critérios de Score (0-10)

```python
materials_score = {
    "perfect": "Materiais distinguíveis por tonalidade e reflexo, texturas sutis",
    "excellent": "Sobreposições claras entre superfícies, materiais visuais distintos",  
    "good": "Tons diferentes para materiais, sem confusão cromática",
    "review": "Confusão entre materiais ou falta de contraste suficiente",
    "poor": "Falta de material distinction, tons acidentais"
}
```

## Exercícios de Treinamento

1. **Material Swap** - Gere mesmo sprite com 2 paletas diferentes (metal vs madeira)
2. **Refleto Test** - Remova specular highlight, materiais ainda distinguíveis?
3. **Textura Layer** - Adicione camada granulação sutil para materialidade

## Aplicação aos Sprites Profissionais

- **Personagens**: Armadura metal + roupas tecido = tons distintos
- **Criaturas**: Piel (tons médios) + escamas (brilho metálico sutil)
- **Enemigos**: Osso (claro) vs carne (escuro) com sombras consistentes

## Referências Técnicas

- "Material Design Guide" - Lospec sobre renderização de materiais
- Pixel monstros com análise reversa de armaduras/superfícies

