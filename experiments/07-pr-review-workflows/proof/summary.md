# V8: gabarito provado em três estados (29/11/2026)

**20 de 20 casos de bug provados** (12 Python, 8 Go), detalhes em `summary-python.md` e `summary-go.md`. Prova: o teste
passa no commit antes da PR (ou o código testado nasceu na PR), falha na PR pelo motivo esperado e passa com a correção.
Revisão externa de 29/11 aplicada (sigstore com teste adaptado, connect-go com `TestConnectionReset`, aws com 20 repetições).

**Força de cada prova (minha leitura):**
- **A, completa (16):** base passa → PR falha pelo motivo esperado → a mesma árvore com só a correção passa: black-5610,
  black-5627, celery-10646, celery-10756, django-21254, django-22039, pydantic-13518, tox-4281, w3lib-291, connect-go-985,
  connect-go-1053, caddy-8284, aws-sdk-go-base-1496, tailscale-21359, sigstore-2355, grpc-go-9226.
- **B, com ressalva (4):** prometheus-19502 e cibuildwheel-3017 (sem base: o código testado nasceu na PR);
  virtualenv-3417 (o estado "correção" é o commit da correção, 204 commits depois, não só o diff dela); pipx-2229 (as
  duas coisas). Nos quatro, a falha na PR é a do bug descrito.
- Elo PR → correção fraco no texto (tox, grpc-go), mas a passagem base → PR mostra que a falha veio da PR.

Controles (8): ainda sem prova; são "sem bug conhecido" pela busca, nunca "sem bugs".
