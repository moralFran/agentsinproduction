# V8: prova em três estados dos casos Go (29/11/2026)

Rodado com `prove.py` em Docker no Mac (`golang:1`, Go 1.27.4): dependências instaladas com rede, testes com `--network none`
e `GOPROXY=off`. Contagem = falhas/execuções (N fixado antes de rodar). Logs em `$V08_WORK/logs/<caso>/`.
Feito por um agente; conferido por mim em 29/11: cada `results/<caso>.json` bate com o `setup/<caso>.json` (teste, regex e contagem).

| caso | provado? | base | pr | fix | adaptações | escopo | observação |
|---|---|---|---|---|---|---|---|
| connect-go-985 | sim | 0/3 | 3/3 falha esperada | 0/3 | nenhuma | subtestes close, do e read de `TestConnectionReset` (drain falha na base e com a correção: outro defeito) | piloto: `unavailable` na base e na correção, `canceled` na PR |
| prometheus-19502 | sim | n/a | 1/1 falha esperada | 0/1 | `GOWORK=off` (o `go.work` recusa o `-mod=mod` do harness) | `TestTargetScraperZstdFeatureFlag`; falha só "disabled rejects the response" | base n/a: o zstd (`enableZstd`) nasceu na #19502 |
| caddy-8284 | sim | 0/20 | 20/20 falha esperada | 0/20 | na base, `server_test.go` copiado inteiro da correção (o hunk conflita com um teste criado pela #8284) | só `TestServer_ServeHTTP_NoBodyClearsReadDeadline`; o outro teste usa `IdleTimeoutReader.SetReadDeadline`, criado pela #8284 | na PR o contexto é cancelado em ~0,10 s ("context canceled", 200 em vez de 204) |
| aws-sdk-go-base-1496 | sim | 0/20 | 20/20 falha esperada | 0/20 | `GOWORK=off`; `fix_parent` d9a47ee e `fix_sha` e834e28 = código da #1503 + testes da #1502; na base, os testes copiados inteiros | os dois `...PooledBufferNotOverwritten` | taxa na PR: 20/20 execuções, os dois testes em todas (40/40); o 1º corpo é sobrescrito pelo 2º |
| connect-go-1053 | sim | 0/20 | 20/20 falha esperada | 0/20 | nenhuma | `TestClientDisconnectBeforeCancel` (connect, grpc, grpc-web) | "got: internal, want: canceled"; saiu determinístico (ServeHTTP em processo) |
| tailscale-21359 | sim | 0/10 | 10/10 falha esperada | 0/10 | na base, `socks5_test.go` copiado inteiro da correção | só `TestTCPBackendReset` (rodada exploratória em `explore-29-11/`: `TestTCPHalfClose` falha na base e na PR, com ENOTCONN; `...ResetMidResponse` falha na base e passa na PR) | `intro_base_sha` (35848427) é o 1º commit da PR, não 16d19a7; `net/socks5` idêntico nos dois. Falha na PR = timeout de 10 s |
| sigstore-2355 | sim | 0/5 | 5/5 falha esperada | 0/5 | **teste adaptado escrito por nós** (`adapted/sigstore-2355/`), derivado de `TestVerifySignatureRoundTrip`, só EC, r e s distintos e de largura completa, copiado via `adapt` | só o teste adaptado (P-256/384/521) | "failed vault verification" com r‖r nas três curvas; o padding é defeito anterior, fora do caso |
| grpc-go-9226 | sim | 0/3 | 3/3 falha esperada | 0/3 | base: `stream_test.go` copiado da correção; fix: `adapt` aplica a #9404 só em `clientconn.go`, `stream.go` e `stream_test.go` (o fallback copiava código de 7 semanas depois, que não compilava) | só `TestDefaultStreamInterceptor`; o teste xDS (filtros veem as chamadas extras, o objetivo da PR) não rodou, decidido lendo o código | elo PR→correção fraco ("foi introduzido", não "regressão"); "RecvMsg was called 2 times..., want 1 time" |

Casos não provados: nenhum.

**Sugestões para o `prove.py` (não aplicadas ainda):** `GOWORK=off` como padrão no Go; fallback por arquivo (ou um campo
`fix_exclude`) em vez de copiar todos os arquivos do diff quando um trecho falha; expor a pasta da prova como variável, para
o `adapt` não precisar de caminho absoluto.
