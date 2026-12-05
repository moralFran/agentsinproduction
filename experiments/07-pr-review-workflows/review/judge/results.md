# V8 · resultados (desblindados em 01/12, regra congelada)

Detecção do bug conhecido, 14 PRs com bug ('yes' conta; 'partial' à parte):

| Método | Achou | Parcial | Não achou |
|---|---|---|---|
| Plain | 11 | 1 | 2 |
| Generalist | 10 | 1 | 3 |
| Specialists | 11 | 1 | 2 |
| Ready-made skill | 10 | 2 | 2 |
| Codex CLI review | 11 | 0 | 3 |

Por PR:

| PR | Plain | Generalist | Specialists | Ready-made skill | Codex CLI review |
|---|---|---|---|---|---|
| aws-sdk-go-base-1496 | ✓ | ✓ | ✓ | ✓ | ✓ |
| black-5610 | ✗ | ✓ | ✓ | ✗ | ✗ |
| caddy-8284 | ✗ | ✗ | ✗ | ✗ | ✓ |
| celery-10646 | ✓ | ✗ | ✓ | ✓ | ✓ |
| celery-10756 | ✓ | ✗ | ✓ | ½ | ✓ |
| connect-go-985 | ✓ | ✓ | ✓ | ✓ | ✓ |
| django-21254 | ✓ | ✓ | ✓ | ✓ | ✓ |
| django-22039 | ✓ | ✓ | ✓ | ✓ | ✓ |
| grpc-go-9226 | ✓ | ✓ | ✗ | ✓ | ✗ |
| pydantic-13518 | ✓ | ✓ | ✓ | ✓ | ✓ |
| sigstore-2355 | ✓ | ✓ | ✓ | ✓ | ✓ |
| tailscale-21359 | ½ | ½ | ½ | ½ | ✗ |
| tox-4281 | ✓ | ✓ | ✓ | ✓ | ✓ |
| w3lib-291 | ✓ | ✓ | ✓ | ✓ | ✓ |

Comparações pareadas (teste do sinal exato, bilateral, p ≤ 0,10; sem correção para múltiplas):

| Par | Só o primeiro achou | Só o segundo achou | p | Leitura |
|---|---|---|---|---|
| A vs P | 1 | 2 | 1.0 | we didn't detect a difference on these PRs |
| B vs P | 1 | 1 | 1.0 | we didn't detect a difference on these PRs |
| C vs P | 0 | 1 | 1.0 | we didn't detect a difference on these PRs |
| C vs A | 1 | 1 | 1.0 | we didn't detect a difference on these PRs |
| B vs A | 2 | 1 | 1.0 | we didn't detect a difference on these PRs |

Ruído (refutadas + inconclusivas; amostra de 2 alegações por revisão nas PRs com bug, todas nos 4 controles, que são PRs sem correção conhecida, não PRs sem bug):

| Método | Alegações por revisão | Julgadas | Confirmadas | Manutenção | Inconclusivas | Refutadas | Alarmes por revisão | Controles: alegações / alarmes / confirmadas |
|---|---|---|---|---|---|---|---|---|
| Plain | 9.83 | 61 | 22 | 30 | 9 | 0 | 0.5 | 33 / 4 / 10 |
| Generalist | 3.89 | 34 | 20 | 9 | 5 | 0 | 0.28 | 11 / 0 / 6 |
| Specialists | 3.44 | 34 | 17 | 12 | 5 | 0 | 0.28 | 9 / 0 / 6 |
| Ready-made skill | 4.11 | 39 | 14 | 15 | 10 | 0 | 0.56 | 11 / 0 / 5 |
| Codex CLI review | 1.78 | 19 | 13 | 3 | 3 | 0 | 0.17 | 4 / 0 / 3 |

Custo e tempo por revisão (18 PRs; o Codex roda no plano ChatGPT, sem custo de API medido):

| Método | US$ total | US$ mediana | Tempo mediano | Tempo máximo |
|---|---|---|---|---|
| Plain | 3.55 | 0.165 | 43 s | 120 s |
| Generalist | 4.37 | 0.207 | 47 s | 175 s |
| Specialists | 24.9 | 1.249 | 82 s | 280 s |
| Ready-made skill | 3.86 | 0.211 | 58 s | 92 s |
| Codex CLI review | — | — | 130 s | 316 s |

Auditoria **depois de abrir a chave** dos votos inconclusivos, com contexto ampliado (diff inteiro e os arquivos dos locais citados, cada um até 120 mil caracteres e 300 mil no total, o que cortou 10 dos 32 pacotes; `audit_inconclusive.py`). Os votos originais continuam valendo na tabela acima:

| Método | Inconclusivos | → confirmados | → manutenção | → refutados | → continuam inconclusivos | Alarmes por revisão depois da auditoria |
|---|---|---|---|---|---|---|
| Plain | 9 | 5 | 2 | 0 | 2 | 0.11 |
| Generalist | 5 | 2 | 0 | 0 | 3 | 0.17 |
| Specialists | 5 | 4 | 1 | 0 | 0 | 0.0 |
| Ready-made skill | 10 | 4 | 0 | 1 | 5 | 0.33 |
| Codex CLI review | 3 | 3 | 0 | 0 | 0 | 0.0 |
