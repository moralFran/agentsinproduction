# V8: three-state proof of the Go cases (29/11/2026)

Run with `prove.py` in Docker on the Mac (`golang:1`, Go 1.27.4): dependencies installed with network, tests with
`--network none` and `GOPROXY=off`. Count = failures/runs (N fixed before running). Logs in `$V08_WORK/logs/<case>/`.
Done by an agent; checked by me on 29/11: each `results/<case>.json` matches `setup/<case>.json` (test, regex and count).

| case | proven? | base | pr | fix | adaptations | scope | note |
|---|---|---|---|---|---|---|---|
| connect-go-985 | yes | 0/3 | 3/3 expected failure | 0/3 | none | subtests close, do and read of `TestConnectionReset` (drain fails at base and with the fix: a different defect) | pilot: `unavailable` at base and fix, `canceled` at the PR |
| prometheus-19502 | yes | n/a | 1/1 expected failure | 0/1 | `GOWORK=off` (the `go.work` rejects the harness's `-mod=mod`) | `TestTargetScraperZstdFeatureFlag`; only "disabled rejects the response" fails | base n/a: zstd (`enableZstd`) was born in #19502 |
| caddy-8284 | yes | 0/20 | 20/20 expected failure | 0/20 | at base, `server_test.go` copied whole from the fix (the hunk conflicts with a test created by #8284) | only `TestServer_ServeHTTP_NoBodyClearsReadDeadline`; the other test uses `IdleTimeoutReader.SetReadDeadline`, created by #8284 | at the PR the context is canceled after ~0.10 s ("context canceled", 200 instead of 204) |
| aws-sdk-go-base-1496 | yes | 0/20 | 20/20 expected failure | 0/20 | `GOWORK=off`; `fix_parent` d9a47ee and `fix_sha` e834e28 = code of #1503 + tests of #1502; at base, the tests copied whole | both `...PooledBufferNotOverwritten` | rate at the PR: 20/20 runs, both tests in every run (40/40); the 1st body is overwritten by the 2nd |
| connect-go-1053 | yes | 0/20 | 20/20 expected failure | 0/20 | none | `TestClientDisconnectBeforeCancel` (connect, grpc, grpc-web) | "got: internal, want: canceled"; turned out deterministic (in-process ServeHTTP) |
| tailscale-21359 | yes | 0/10 | 10/10 expected failure | 0/10 | at base, `socks5_test.go` copied whole from the fix | only `TestTCPBackendReset` (exploratory run in `explore-29-11/`: `TestTCPHalfClose` fails at base and at the PR, with ENOTCONN; `...ResetMidResponse` fails at base and passes at the PR) | `intro_base_sha` (35848427) is the PR's 1st commit, not 16d19a7; `net/socks5` identical in both. Failure at the PR = 10 s timeout |
| sigstore-2355 | yes | 0/5 | 5/5 expected failure | 0/5 | **adapted test written by us** (`adapted/sigstore-2355/`), derived from `TestVerifySignatureRoundTrip`, EC only, distinct full-width r and s, copied via `adapt` | only the adapted test (P-256/384/521) | "failed vault verification" with r‖r on the three curves; the padding is an earlier defect, outside the case |
| grpc-go-9226 | yes | 0/3 | 3/3 expected failure | 0/3 | base: `stream_test.go` copied from the fix; fix: `adapt` applies #9404 only to `clientconn.go`, `stream.go` and `stream_test.go` (the fallback copied code from 7 weeks later, which did not compile) | only `TestDefaultStreamInterceptor`; the xDS test (filters see the extra calls, the PR's goal) did not run, decided by reading the code | weak PR→fix link ("was introduced", not "regression"); "RecvMsg was called 2 times..., want 1 time" |

Cases not proven: none.

**Suggestions for `prove.py` (not applied yet):** `GOWORK=off` as the default for Go; a per-file fallback (or a
`fix_exclude` field) instead of copying every file of the diff when one hunk fails; expose the proof folder as a variable,
so `adapt` does not need an absolute path.
