# V8 · reprodução do defeito no controle django-ctl-21754 (01/12/2026)

- Árvore: snapshot do merge da PR (`snapshots/django-ctl-21754/tree`), copiada para uma pasta temporária; o teste
  `test_v08_repro.py` foi posto em `tests/admin_changelist/`.
- Imagem `aip-v08-djrepro:img` (python:3.12-slim + `pip install -e .` da árvore, com rede só na instalação).
- Execução **sem rede**: `docker run --rm --network none ... python runtests.py admin_changelist.test_v08_repro -v 2`.
- Resultado: `ok`, com `REPRODUCED: ValueError("Field 'status' expected a number but got ''.")`.
- Caminho até a página: `ChangeList.get_queryset()` (`django/contrib/admin/views/main.py`, ~510) chama
  `get_search_results()` fora do `try` que converte erros em `IncorrectLookupParameters`, então o ValueError sobe como
  erro 500. Isso foi conferido lendo o código; a reprodução roda no nível do método, não numa requisição HTTP completa.
