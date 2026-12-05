# V8: prova em três estados, casos Python (29/11/2026)

`prove.py` em Docker; deps resolvidas com `--exclude-newer` (dia seguinte à correção); testes com `--network none`.
Notação: veredito (falhas/execuções). **11 de 11 provados.** Feito por um agente; conferido por mim em 29/11: cada
`results/<caso>.json` bate com o `setup/<caso>.json`, e no pipx a falha na PR é o marcador do venv em uso que sumiu
depois do rename que falhou (o bug descrito).

| caso | provado? | base | pr | fix | adaptações | escopo | observação |
|---|---|---|---|---|---|---|---|
| black-5610 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | `pytest<9` (o 9.2 quebra `tests/optional.py` sob `filterwarnings=error`) | `fmtskip_consecutive_statements` | piloto; "produced invalid code" |
| black-5627 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | nenhuma | `preview_long_dict_values` | `produced invalid code`; sem pin de pytest |
| pipx-2229 | sim | n/a | fail-expected (1/1) | pass (0/1) | imagem completa (git); cache de pacotes no setup; **fix = commit da correção** | 3 testes da correção | base: `VenvBackup` não existia; PR: 2 de 3 com `FileNotFoundError` (venv em uso apagado) |
| cibuildwheel-3017 | sim | n/a | fail-expected (1/1) | pass (0/1) | teste da correção anexado em base/pr; fix copiou `venv.py` | teste unitário | base: `PIP_CERT` é recurso da #3017 (`KeyError`) |
| virtualenv-3417 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | slim; venv recriado; teste anexado; **fix = commit da correção** (204 commits depois) | `shell-header` | as outras 2 parametrizações já falham na base; PR: `SyntaxError` |
| tox-4281 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | venv recriado | 2 testes | elo fraco, mas a correção reverte a linha da #4281 |
| celery-10756 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | teste copiado na base | `test_map_during_cached_iteration` | os outros 2 testam o recurso da PR |
| celery-10646 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | teste copiado na base | 6 casos | `IndexError` |
| w3lib-291 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | asserts da correção copiados num teste parametrizado (`adapted/`) | comma, crlf, comma-two-essences | `quoted-comma` falha na base (as aspas são da #291) |
| django-22039 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | nenhuma | teste de verbatim | o de comment depende da tokenização da PR |
| django-21254 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | testes copiados na base | `test_no_auto_transaction_async` | `unawaited coroutine` |
| pydantic-13518 | sim | pass (0/1) | fail-expected (1/1) | pass (0/1) | pydantic-core do PyPI | `test_secretstr_equality` | `TypeError` não-ASCII |

Casos não provados: nenhum.

**Escopos reduzidos:** nos casos acima, as partes deixadas de fora falham na base e passam na correção: testam o recurso
que a própria PR criou, não a regressão. Ficar só com a parte que passa na base é o que prova que a PR introduziu a falha.

**Sugestões para o `prove.py` (não aplicadas ainda):** fixar `uv venv --python /usr/local/bin/python3` (o uv baixava um
CPython 3.15 que some no container do teste); `apt-get` do setup não passa para o container do teste; o git no container
não usa o `.git` da worktree; um caminho para correções que dependem de commits intermediários.
