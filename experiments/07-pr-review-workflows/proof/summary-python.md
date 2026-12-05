# V8: three-state proof, Python cases (29/11/2026)

`prove.py` in Docker; deps resolved with `--exclude-newer` (the day after the fix); tests with `--network none`.
Notation: verdict (failures/runs). **12 of 12 proven** (the Portuguese original said "11 of 11" above this same 12-row
table; corrected in the translation). Done by an agent; checked by me on 29/11: each `results/<case>.json` matches
`setup/<case>.json`, and in pipx the failure at the PR is the marker of the venv in use that disappeared after the failed
rename (the described bug).

| case | proven? | base | pr | fix | adaptations | scope | note |
|---|---|---|---|---|---|---|---|
| black-5610 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | `pytest<9` (9.2 breaks `tests/optional.py` under `filterwarnings=error`) | `fmtskip_consecutive_statements` | pilot; "produced invalid code" |
| black-5627 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | none | `preview_long_dict_values` | `produced invalid code`; no pytest pin |
| pipx-2229 | yes | n/a | fail-expected (1/1) | pass (0/1) | full image (git); package cache in the setup; **fix = the fix commit** | 3 tests of the fix | base: `VenvBackup` did not exist; PR: 2 of 3 with `FileNotFoundError` (venv in use deleted) |
| cibuildwheel-3017 | yes | n/a | fail-expected (1/1) | pass (0/1) | the fix's test attached at base/pr; fix copied `venv.py` | unit test | base: `PIP_CERT` is a feature of #3017 (`KeyError`) |
| virtualenv-3417 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | slim; venv recreated; test attached; **fix = the fix commit** (204 commits later) | `shell-header` | the other 2 parametrizations already fail at base; PR: `SyntaxError` |
| tox-4281 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | venv recreated | 2 tests | weak link, but the fix reverts the line from #4281 |
| celery-10756 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | test copied at base | `test_map_during_cached_iteration` | the other 2 test the PR's feature |
| celery-10646 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | test copied at base | 6 cases | `IndexError` |
| w3lib-291 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | the fix's asserts copied into a parametrized test (`adapted/`) | comma, crlf, comma-two-essences | `quoted-comma` fails at base (the quotes come from #291) |
| django-22039 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | none | verbatim test | the comment one depends on the PR's tokenization |
| django-21254 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | tests copied at base | `test_no_auto_transaction_async` | `unawaited coroutine` |
| pydantic-13518 | yes | pass (0/1) | fail-expected (1/1) | pass (0/1) | pydantic-core from PyPI | `test_secretstr_equality` | non-ASCII `TypeError` |

Cases not proven: none.

**Reduced scopes:** in the cases above, the parts left out fail at base and pass with the fix: they test the feature the
PR itself created, not the regression. Keeping only the part that passes at base is what proves the PR introduced the
failure.

**Suggestions for `prove.py` (not applied yet):** pin `uv venv --python /usr/local/bin/python3` (uv downloaded a CPython
3.15 that disappears in the test container); the setup's `apt-get` does not carry over to the test container; git in the
container does not use the worktree's `.git`; a path for fixes that depend on intermediate commits.
