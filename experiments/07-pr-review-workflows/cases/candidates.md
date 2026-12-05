# V8: case candidates (mining of 29/11/2026)

Source: the GitHub API, read only (`gh api` / `gh search`). Full data in `candidates.json`.
Nothing was cloned or run; the fail/pass proof is left to Docker.

**Summary:** 20 bug cases (12 Python, 8 Go, 16 repos, at most 2 per repo) and 8 controls.

## Bug cases

| # | repo | PR (intro → fix) | merge | size (+/−, files) | bug in one line | regression test | diff. |
|---|---|---|---|---|---|---|---|
| 1 | psf/black | #5627 → #5710 | 14/11 | +126/−33, 7 | with `--preview`, a dict value whose key has an operator loses its parentheses and Black gives INTERNAL ERROR | `tests/data/cases/preview_long_dict_values.py` (via `test_simple_format`) | easy |
| 2 | psf/black | #5610 → #5626 | 26/10 | +138/−2, 3 | two consecutive statements with `# fmt: skip` get joined on the same line and Black gives INTERNAL ERROR | `tests/data/cases/fmtskip_consecutive_statements.py` (new) | easy |
| 3 | pypa/pipx | #2229 → #2350 | 28/10 | +123/−26, 5 | if moving the venv to the trash fails during `install --force`, the rollback deletes the live venv | `tests/test_transaction.py::test_remove_venv_keeps_the_venv_when_the_rename_keeps_failing` (+2) | easy |
| 4 | pypa/cibuildwheel | #3017 → #3023 | 21/10 | +89/−8, 7 | the virtualenv call on the host receives the target's environment (PIP_CERT etc.) | `unit_test/venv_test.py::test_virtualenv_host_call_ignores_target_env` | easy |
| 5 | pypa/virtualenv | #3417 → #3670 | 17/10 | +154/−2, 4 | with `--seeder pip`, a path containing a line feed leaves path text in the script's Python body | `tests/unit/seed/embed/test_bootstrap_link_via_app_data.py::test_pip_launcher_keeps_line_feed_path_in_header` | medium |
| 6 | tox-dev/tox | #4281 → #4367 | 29/10 | +166/−71, 9 | `--runner virtualenv` fails because the built-in runners are not registered in the preliminary parse | `tests/plugin/test_plugin.py::test_builtin_runner_cli_choice` | medium |
| 7 | celery/celery | #10756 → #10823 | 03/10 | +80/−2, 3 | `map()` on a `_regen` during iteration through the cache is ignored and the group's tasks get no stamp | `t/unit/utils/test_functional.py::test_regen::test_map_during_cached_iteration` | easy |
| 8 | celery/celery | #10646 → #10834 | 17/09 | +427/−7, 3 | chain = empty group + empty chain raises IndexError instead of an empty GroupResult | `t/unit/tasks/test_canvas.py::test_chain::test_chain_empty_group_followed_by_empty_chain` (+2) | easy |
| 9 | scrapy/w3lib | #291 → #293 | 28/07 | +45/−2, 2 | `http_content_type_encoding` returns None when something comes after the charset (`charset=utf-8, text/html`) | `tests/test_encoding.py::TestRequestEncoding::test_http_encoding_header` (only the comma/CRLF asserts) | easy |
| 10 | django/django | #22039 → #22189 | 13/10 | +223/−41, 5 | `{%endcomment%}`/`{%endverbatim%}` without spaces no longer close the block | `test_comment.py::CommentSyntaxTests::test_tags_without_spaces`, `test_verbatim.py::VerbatimTagTests::test_tags_without_spaces` | easy |
| 11 | django/django | #21254 → #22064 | 13/07 | +23/−4, 2 | `@non_atomic_requests` on an async view returns a sync wrapper | `tests/handlers/tests.py::TransactionsPerRequestTests::test_no_auto_transaction_async` | easy |
| 12 | pydantic/pydantic | #13518 → #13537 | 29/07 | +35/−6, 1 | `SecretStr('café') == SecretStr('café')` raises TypeError | `tests/test_types.py::test_secretstr_equality` (3 asserts) | medium |
| 13 | prometheus/prometheus | #19502 → #19554 | 28/08 | +182/−86, 6 | with the zstd feature flag off, the scrape still accepts a zstd response | `scrape/scrape_test.go::TestTargetScraperZstdFeatureFlag` | medium |
| 14 | caddyserver/caddy | #8284 → #8400 | 29/10 | +353/−28, 4 | clearing the handler's read deadline installs `read_body` as a hard deadline and cuts long responses | `TestIdleTimeoutReaderTerminalBodyDropsHardDeadline`, `TestServer_ServeHTTP_NoBodyClearsReadDeadline` | easy |
| 15 | hashicorp/aws-sdk-go-base | #1496 → #1503 | 23/07 | +360/−50, 6 | a pooled buffer goes back to the pool too early and one request's body overwrites another's | `TestDefaultResponseBodyLoggerPooledBufferNotOverwritten`, `TestDefaultRequestBodyLoggerPooledBufferNotOverwritten` (from PR #1502) | easy |
| 16 | connectrpc/connect-go | #985 → #1053 | 23/09 | +54/−0, 2 | client transport failures become CodeCanceled instead of CodeUnavailable (no retry) | `connecthttp/client_ext_test.go::TestConnectionReset`, `duplex_http_call_test.go::TestWriteSenderClientDisconnected` | easy |
| 17 | connectrpc/connect-go | #1053 → #1067 | 30/10 | +195/−7, 4 | a client disconnect during the server's read no longer becomes CodeCanceled | `connecthttp/connect_ext_test.go::TestClientDisconnectBeforeCancel` | easy |
| 18 | tailscale/tailscale | #21359 → #21524 | 17/09 | +167/−15, 6 | the SOCKS5 proxy shuts down the read side after FIN and does not tear down both connections when one fails | `net/socks5/socks5_test.go::TestTCPBackendReset`, `TestTCPBackendResetMidResponse` | medium |
| 19 | sigstore/sigstore | #2355 → #2410 | 31/07 | +74/−59, 3 | Azure KMS's ECDSA signature comes out as r‖r instead of r‖s and verification fails | `pkg/signature/kms/azure/signer_roundtrip_test.go::TestVerifySignatureRoundTrip`, `TestVerifySignatureECFixedWidthEncoding` | easy |
| 20 | grpc/grpc-go | #9226 → #9404 | 22/07 | +198/−45, 4 | user interceptors see the extra CloseSend and 2nd RecvMsg of `defaultStreamInterceptor` | `stream_test.go: TestDefaultStreamInterceptor` (changed), `test/xds/...: TestDefaultStreamInterceptor_InteractionWithXDSFilters` | medium |

Merge dates in 2026. Licenses: MIT (black, pipx, virtualenv, tox, pydantic), BSD-2 (cibuildwheel), BSD-3 (celery, w3lib,
django, tailscale), Apache-2.0 (prometheus, caddy, connect-go, sigstore, grpc-go), MPL-2.0 (aws-sdk-go-base).

## Controls ("no known bug", never "no bug")

| repo | PR | merge | size (+/−, files) | change | later mentions found |
|---|---|---|---|---|---|
| psf/black | #5430 | 24/09 | +52/−0, 3 | crash with `# fmt: skip` in a group of decorated functions in stubs | only the release PR #5478 |
| celery/celery | #10668 | 21/09 | +373/−36, 11 | revoked tasks running after mingle merges stamps | none |
| django/django | #21754 | 31/08 | +212/−14, 6 | `__exact` search in the admin changelist | none (not even a "Regression in fe81969e83" commit) |
| caddyserver/caddy | #7975 | 31/08 | +61/−1, 2 | off-by-one in the port range of `ParseNetworkAddress` | release #8091 and an external bump |
| connectrpc/connect-go | #955 | 13/08 | +49/−2, 2 | off-by-one in `WithHTTPGetMaxURLSize` | release #972 and an external bump |
| tailscale/tailscale | #21331 | 17/09 | +89/−59, 4 | panic in `net/packet` with an invalid IPv4 IHL | none |
| prometheus/prometheus | #19796 | 23/09 | +68/−7, 2 | data race between `SetClient` and in-flight sends | open PR #19026 (only cites it in a rebase) and a generic Loki issue |
| pypa/cibuildwheel | #2953 | 02/08 | +150/−2, 3 | download retry on a short network drop | none |

Search used for each control: the PR's timeline (cross-references), a search for issues/PRs citing `#N` after the merge,
and a search for commits citing `#N`. Reserve control: pypa/pipx #2041 (+60/−2, 4 files, no mentions).

## Shortlist (the 10 best, in order)

1. **aws-sdk-go-base #1496 → #1503**: real corruption between requests, the fix PR says "The PR #1496 introduced a bug", a pure Go unit test, a small module.
2. **sigstore #2355 → #2410**: a clear cryptography bug (r‖r), an explicit link with versions, a round-trip test in its own Go module.
3. **django #21254 → #22064**: a 27-line intro, a "Regression in bdbda29c3e" link in the commit, a short test with SQLite.
4. **celery #10646 → #10834**: a crash (IndexError) with a minimal reproduction, an explicit link, unit tests only.
5. **django #22039 → #22189**: a template regex, an explicit link, two small tests, runs with `runtests.py`.
6. **black #5610 → #5626**: an easy-to-reproduce crash, a "regression from #5610" link, a data test with no dependencies.
7. **pipx #2229 → #2350**: data loss (deletes the venv), the fix explains the cause in #2229's diff, unit tests.
8. **connect-go #985 → #1053**: a 54-line intro, a mapping error with an effect on retry, an explicit link.
9. **cibuildwheel #3017 → #3023**: a "regression introduced in #3017" link, a pure unit test.
10. **caddy #8284 → #8400**: the fix's title says "regression from #8284", a truncated response is serious behavior; the test depends on timing (check flakiness).

## Reserves (promote if a case is lost in the proof)

- celery #9604 → #10626: "Fixes a regression in #9604 since `sig.tasks` may be a tuple." (intro +46/−4).
- celery #10769 → #10818 (DST in Beat, intro +407/−13) and #10504 → #10612 (compression in Redis, a unit test with a mock).
- scrapy/w3lib #288 → #332: "Fix some regressions introduced in #288" (intro +40/−2).
- pydantic #13573 → #13690: "Unreleased regression from #13573" (MutableSequence; intro +243/−265 includes `uv.lock`).
- pydantic-settings #1089 → #1097: an explicit link, but the fix replaces the intro's tests and came out 5 min later.
- django #21982 → #22322: "Regression in 0804aed320" (intro +494/−45, 15 files; the same code as case 10).
- kubernetes-sigs/karpenter #3633 → #3653: "returns NodeClaimNotFound as before #3633"; a Ginkgo test with a fake client.
- kubernetes-sigs/kueue #19173 → #19393: "Fixes a regression from #19173"; a table case in `workload_test.go`.
- go-gitea/gitea #38706 → #38728: "The regression was introduced in PR #38706"; gitea's tests may need database fixtures.
- sympy #30882 → #30986: "Corrects an overgeneralization introduced in #30882"; a large fix (+258/−158).
- nats-server #8451 → #8949: an explicit link, but the fix changes `server.go`, which the intro did not touch (only the test overlaps).
- black #5237 → #5650 and pypa/packaging #1439 → #1492: the link exists, but it is not clear whether the defect was born in the PR's diff.
- python/mypy #21982 → #21984: an explicit link, but the intro has 878 lines and 17 files (above the limit), and mypyc needs a C compiler.

## Rejected

- pallets/click #3818 → #3829: the "fix" is documentation only.
- pypa/pip #14157 → #14161: only adds tests; there is no bug.
- pypa/virtualenv #3430 → #3676: "restriction introduced in #3430", but the child-process defect looks older.
- agronholm/apscheduler #1138 → #1143: a backport of the fix itself, not a correction.
- aio-libs/aiohttp #13226 → #13297: a revert of a release workflow, no test.
- labstack/echo #3133 → #3132: a backport to v4, not a correction.
- open-telemetry/opentelemetry-go #9181 → #9203: extends the feature to other exporters; does not fix a bug of #9181.
- google/adk-go #2120 → #2393: only "Related"; broadens panic recovery.
- kubernetes-sigs/metrics-server #1890 → #1898: an e2e-test-only change.
- kubernetes-sigs/kueue #16994 → #19329: the fix only cites #16994's check; it does not attribute the bug to it.
- caddyserver/caddy #8027 → #8269: cites #8027 only to preserve behavior; the leak looks older.
- charmbracelet/crush #3328 → #3359 and #3678 → #3708: FSL-1.1 license, not open.
- hashicorp/terraform-provider-aws #48729 → #49340: the acceptance tests need AWS.
- hashicorp/consul-k8s #5683 → #5844 and #5814 → #5845 (MPL-2.0): not evaluated in depth; the ACL tests seem to need a test Consul server (inferred).
- prometheus/common #894 → #966: an intro with 1,273 lines.
- helm/helm #32056 → #32217 and redis/go-redis #3842 → #3936: intro merged on 11/06/2026, before the window.
- bufbuild/protovalidate-go #316 → #325 and kubernetes-sigs/controller-runtime #3515: fix from June/May 2026, intro before the window.
- django (several 2026 "Regression in <sha>"): intro before 01/07 (e.g. 856c915326, 0c634de4e6, 087bb9e8f3, 4cecf30395).
- django d3954c9813 and c896b3e536: the intro is a security-release commit (CVE), with no public PR.
- python/mypy #22097 → #22098: a performance improvement, not a regression.
- sympy #30037 → #30144: no regression link.
- containerd #13799 → #14119 and pydantic #13539 → #13547: reverts with no regression test.
- prometheus/node_exporter #3795, kubernetes-sigs/kueue #18307, hashicorp/terraform-provider-azurerm #33087: CI, release or bulk tests, not a behavior bug.

## What was verified and what was inferred

- **Verified in the API**: PR numbers, merge dates, merge SHAs, the first parent of the merge commit (used as
  `intro_base_sha`), sizes, file lists and overlap, test names (taken from the patches; Python classes checked in the file
  at the fix commit), licenses and the quotes in `link_evidence`.
- **Inferred**: that the regression test fails at the intro's head and passes after the fix; the difficulty; the test
  commands; in cases 5 (virtualenv), 6 (tox) and 20 (grpc-go), that the defect comes from the PR's own diff (an implicit
  link, or one made by the issue's author).
- **Watch out in the proof**: in case 15 the fix's code is in #1503 and the tests in #1502; in case 19 the test file is
  new and must be copied to the intro's head; cases 16 and 17 are chained (16's fix is 17's intro); cases 14 and 17 depend
  on timing or a race and must run with `-count`.

## External review of 29/11 (pasted by Francisco) and the proof protocol

Checked by me in the API before changing anything:
1. **sigstore #2355:** the test `TestVerifySignatureECFixedWidthEncoding` mixes the regression with an earlier defect.
   Zero-padding of r and s was already missing before the PR (at `b34fd13`, `signer.go` joins `r.Bytes()` and
   `s.Bytes()` with no fixed width). The PR's regression is r duplicated in place of s. **Proof:** an adapted check, with
   distinct full-width r and s; the padding becomes an earlier defect, tested separately and outside this PR's answer key.
2. **connect-go #985:** `TestWriteSenderClientDisconnected` does not prove the defect: the PR only touched
   `connecthttp/error.go` and `internal/memhttp/listener.go`, and `writeSender.Send` already returned the raw error before
   it. **Proof:** `TestConnectionReset` (client side, `client_ext_test.go`).
3. **aws-sdk-go-base #1496:** the tests depend on the second `Get()` of the `sync.Pool` returning the same buffer, which Go
   does not guarantee. **Proof with repetitions** (`-count=N`, N fixed beforehand), recording the failure rate in each state.

**Three-state proof, for every bug case** (replaces "fails before the fix and passes after", which would admit older
defects):
- **base** (the commit before the PR) → the test **passes**; if the tested function did not exist before, record "not
  applicable" with the reason;
- **PR** (the PR's merge) → the test **fails for the expected reason** (check the message or the assertion, not only the
  exit code);
- **PR + fix** (the same tree with the fix applied) → the test **passes**.
Every adaptation (a copied test, changed values, an adjusted import) is recorded. Timing or race tests run with
repetitions in all three states. Everything in a Docker container on the Mac, with no network after installing the
dependencies.
