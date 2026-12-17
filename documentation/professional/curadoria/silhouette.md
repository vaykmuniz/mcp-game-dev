# Pixel Art Silhouette - Guia da Curadoria Profissional

Princípios para avaliação de sprites profissionais em jogos 2D.

## Princípios Essenciais

### Definição Clara de Silhueta

1. **Contraste com Fundo**
   - Objetos devem se distinguir claramente do cenário
   - Bordas suaves não comprometem silhueta (anti-aliasing estratégico)
   - Teste de fundo: sprite funciona em 10+ cores diferentes?

2. **Identificação por Forma**
   - Silhueta única para personagem/monstro/enimigo
   - Reconhecimento instantâneo mesmo sem luz/cores
   - Evite formas genéricas (quadrados, círculos vazios)

3. **Simplicidade vs Detalhes**
   - 80% do reconhecimento = forma essencial
   - 20% de detalhes refinam identidade sem complicar silhueta
   - Exemplo: Espada = lâmina fina + cabo espesso

### Critérios de Score (0-10)

```python
silhouette_score = {
    "perfect": "Silhueta instantaneamente reconhecível em preto/branco",
    "excellent": "Forma clara, bordas definidas, sem ambiguidade",  
    "good": "Reconhecimento >80%, detalhes funcionais preservados",
    "review": "Bordas suaves mas forma legível",
    "poor": "Silhueta fraca ou indistinguível de fundo"
}
```

## Exercícios de Treinamento

1. **Teste de Silhueta** - Gire sprite 360° em preto/branco
2. **Remove Células** - Elimine metade das células visíveis, silhueta persiste?
3. **Fundo Branco** - Teste com fundo puro branco (#FFFFFF)

## Aplicação aos Sprites Profissionais

- **Personagens**: Cabeça grande + corpo distinto = boa silhueta
- **Criaturas**: Formas orgânicas distintas dos inimigos comuns
- **Enemigos**: Diferenciação clara por arma/morfologia única

## Referências Técnicas

- "Pixel Art Silhouette Guide" - 5 princípios do design
- OGA sprites de "character studies" para análise comparativa

