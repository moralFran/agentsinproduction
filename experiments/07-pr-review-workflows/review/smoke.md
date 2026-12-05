# V8: fumaça (29/11/2026)

Caso fora da amostra: celery #9604 (+46/−4, 4 arquivos; reserva da busca, não provado, não pontuado). Opus 5.5, os quatro
métodos uma vez, teto US$ 10 aprovado pelo Francisco ("Sim, teto US$ 10"). Limites: 16.000 tokens de saída por chamada,
40 voltas e 60 chamadas de ferramenta por agente; verificadores 8.000 / 15 / 20.

| método | custo | tempo | voltas | ferramentas | achou o bug conhecido? |
|---|---|---|---|---|---|
| P · Plain | US$ 0,139 | 42 s | 5 | 7 | sim |
| A · Checklist | US$ 0,178 | 55 s | 12 | 12 | sim |
| C · Skill pronta | US$ 0,159 | 40 s | 9 | 9 | sim |
| B · Especialistas + verificação | US$ 1,074 | 90 s | 4 especialistas (7–15 ferramentas cada), 5 verificações, 1 síntese | — | sim |

Total US$ 1,549 em 91 chamadas, nenhuma com erro (ledger.json e ledger-calls.jsonl).

**Observações (fumaça, não resultado):**
- O bug deste caso está no próprio diff (`sig.tasks[-1] |= ...` numa tupla), e os quatro acharam. Risco de teto: em casos
  fáceis assim, todos acertam e a diferença some; os casos da amostra são maiores (média de 185 linhas mudadas, contra 50)
  e o bug costuma depender de código fora do diff.
- Nos especialistas, 4 dos 5 achados confirmados eram o mesmo bug visto por áreas diferentes; a síntese juntou. O custo de B
  é ~7× o de um agente único.
