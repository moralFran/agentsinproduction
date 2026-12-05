# V8: candidatos a casos (mineração de 29/11/2026)

Fonte: API do GitHub, só leitura (`gh api` / `gh search`). Dados completos em `candidates.json`.
Nada foi clonado nem executado; a prova de falha/passa fica para o Docker.

**Resumo:** 20 casos de bug (12 Python, 8 Go, 16 repos, no máximo 2 por repo) e 8 controles.

## Casos de bug

| # | repo | PR (intro → fix) | merge | tamanho (+/−, arq.) | bug em uma linha | teste de regressão | dif. |
|---|---|---|---|---|---|---|---|
| 1 | psf/black | #5627 → #5710 | 14/11 | +126/−33, 7 | com `--preview`, valor de dict com chave com operador perde os parênteses e o Black dá INTERNAL ERROR | `tests/data/cases/preview_long_dict_values.py` (via `test_simple_format`) | fácil |
| 2 | psf/black | #5610 → #5626 | 26/10 | +138/−2, 3 | duas instruções seguidas com `# fmt: skip` são coladas na mesma linha e o Black dá INTERNAL ERROR | `tests/data/cases/fmtskip_consecutive_statements.py` (novo) | fácil |
| 3 | pypa/pipx | #2229 → #2350 | 28/10 | +123/−26, 5 | se mover o venv para a lixeira falha no `install --force`, o rollback apaga o venv vivo | `tests/test_transaction.py::test_remove_venv_keeps_the_venv_when_the_rename_keeps_failing` (+2) | fácil |
| 4 | pypa/cibuildwheel | #3017 → #3023 | 21/10 | +89/−8, 7 | a chamada do virtualenv no host recebe o ambiente do alvo (PIP_CERT etc.) | `unit_test/venv_test.py::test_virtualenv_host_call_ignores_target_env` | fácil |
| 5 | pypa/virtualenv | #3417 → #3670 | 17/10 | +154/−2, 4 | com `--seeder pip`, caminho com quebra de linha deixa texto do caminho no corpo Python do script | `tests/unit/seed/embed/test_bootstrap_link_via_app_data.py::test_pip_launcher_keeps_line_feed_path_in_header` | média |
| 6 | tox-dev/tox | #4281 → #4367 | 29/10 | +166/−71, 9 | `--runner virtualenv` falha porque os runners embutidos não são registrados no parse preliminar | `tests/plugin/test_plugin.py::test_builtin_runner_cli_choice` | média |
| 7 | celery/celery | #10756 → #10823 | 03/10 | +80/−2, 3 | `map()` num `_regen` durante a iteração pelo cache é ignorado e tarefas do grupo ficam sem stamp | `t/unit/utils/test_functional.py::test_regen::test_map_during_cached_iteration` | fácil |
| 8 | celery/celery | #10646 → #10834 | 17/09 | +427/−7, 3 | chain = grupo vazio + chain vazia levanta IndexError em vez de GroupResult vazio | `t/unit/tasks/test_canvas.py::test_chain::test_chain_empty_group_followed_by_empty_chain` (+2) | fácil |
| 9 | scrapy/w3lib | #291 → #293 | 28/07 | +45/−2, 2 | `http_content_type_encoding` devolve None quando algo vem depois do charset (`charset=utf-8, text/html`) | `tests/test_encoding.py::TestRequestEncoding::test_http_encoding_header` (só os asserts de vírgula/CRLF) | fácil |
| 10 | django/django | #22039 → #22189 | 13/10 | +223/−41, 5 | `{%endcomment%}`/`{%endverbatim%}` sem espaços não fecham mais o bloco | `test_comment.py::CommentSyntaxTests::test_tags_without_spaces`, `test_verbatim.py::VerbatimTagTests::test_tags_without_spaces` | fácil |
| 11 | django/django | #21254 → #22064 | 13/07 | +23/−4, 2 | `@non_atomic_requests` numa view async devolve wrapper síncrono | `tests/handlers/tests.py::TransactionsPerRequestTests::test_no_auto_transaction_async` | fácil |
| 12 | pydantic/pydantic | #13518 → #13537 | 29/07 | +35/−6, 1 | `SecretStr('café') == SecretStr('café')` levanta TypeError | `tests/test_types.py::test_secretstr_equality` (3 asserts) | média |
| 13 | prometheus/prometheus | #19502 → #19554 | 28/08 | +182/−86, 6 | com a feature flag de zstd desligada, o scrape ainda aceita resposta zstd | `scrape/scrape_test.go::TestTargetScraperZstdFeatureFlag` | média |
| 14 | caddyserver/caddy | #8284 → #8400 | 29/10 | +353/−28, 4 | limpar o read deadline do handler instala `read_body` como deadline duro e corta respostas longas | `TestIdleTimeoutReaderTerminalBodyDropsHardDeadline`, `TestServer_ServeHTTP_NoBodyClearsReadDeadline` | fácil |
| 15 | hashicorp/aws-sdk-go-base | #1496 → #1503 | 23/07 | +360/−50, 6 | buffer do pool volta ao pool cedo demais e o corpo de uma requisição sobrescreve o de outra | `TestDefaultResponseBodyLoggerPooledBufferNotOverwritten`, `TestDefaultRequestBodyLoggerPooledBufferNotOverwritten` (do PR #1502) | fácil |
| 16 | connectrpc/connect-go | #985 → #1053 | 23/09 | +54/−0, 2 | falhas de transporte do cliente viram CodeCanceled em vez de CodeUnavailable (sem retry) | `connecthttp/client_ext_test.go::TestConnectionReset`, `duplex_http_call_test.go::TestWriteSenderClientDisconnected` | fácil |
| 17 | connectrpc/connect-go | #1053 → #1067 | 30/10 | +195/−7, 4 | desconexão do cliente durante a leitura no servidor deixa de virar CodeCanceled | `connecthttp/connect_ext_test.go::TestClientDisconnectBeforeCancel` | fácil |
| 18 | tailscale/tailscale | #21359 → #21524 | 17/09 | +167/−15, 6 | proxy SOCKS5 faz shutdown do lado de leitura após FIN e não derruba as duas conexões quando uma falha | `net/socks5/socks5_test.go::TestTCPBackendReset`, `TestTCPBackendResetMidResponse` | média |
| 19 | sigstore/sigstore | #2355 → #2410 | 31/07 | +74/−59, 3 | assinatura ECDSA do Azure KMS sai como r‖r em vez de r‖s e a verificação falha | `pkg/signature/kms/azure/signer_roundtrip_test.go::TestVerifySignatureRoundTrip`, `TestVerifySignatureECFixedWidthEncoding` | fácil |
| 20 | grpc/grpc-go | #9226 → #9404 | 22/07 | +198/−45, 4 | interceptors do usuário enxergam o CloseSend e o 2º RecvMsg extras do `defaultStreamInterceptor` | `stream_test.go: TestDefaultStreamInterceptor` (alterado), `test/xds/...: TestDefaultStreamInterceptor_InteractionWithXDSFilters` | média |

Datas de merge em 2026. Licenças: MIT (black, pipx, virtualenv, tox, pydantic), BSD-2 (cibuildwheel), BSD-3 (celery, w3lib,
django, tailscale), Apache-2.0 (prometheus, caddy, connect-go, sigstore, grpc-go), MPL-2.0 (aws-sdk-go-base).

## Controles ("sem bug conhecido", nunca "sem bug")

| repo | PR | merge | tamanho (+/−, arq.) | mudança | menções posteriores encontradas |
|---|---|---|---|---|---|
| psf/black | #5430 | 24/09 | +52/−0, 3 | crash com `# fmt: skip` em grupo de funções decoradas em stubs | só o PR de release #5478 |
| celery/celery | #10668 | 21/09 | +373/−36, 11 | tarefas revogadas rodando após o mingle mesclar stamps | nenhuma |
| django/django | #21754 | 31/08 | +212/−14, 6 | busca `__exact` no changelist do admin | nenhuma (nem commit "Regression in fe81969e83") |
| caddyserver/caddy | #7975 | 31/08 | +61/−1, 2 | off-by-one no intervalo de portas de `ParseNetworkAddress` | release #8091 e bump externo |
| connectrpc/connect-go | #955 | 13/08 | +49/−2, 2 | off-by-one em `WithHTTPGetMaxURLSize` | release #972 e bump externo |
| tailscale/tailscale | #21331 | 17/09 | +89/−59, 4 | panic em `net/packet` com IHL IPv4 inválido | nenhuma |
| prometheus/prometheus | #19796 | 23/09 | +68/−7, 2 | data race entre `SetClient` e envios em andamento | PR aberto #19026 (só cita no rebase) e issue genérica do Loki |
| pypa/cibuildwheel | #2953 | 02/08 | +150/−2, 3 | retry de download em queda curta de rede | nenhuma |

Busca usada em cada controle: timeline do PR (cross-references), busca de issues/PRs que citam `#N` depois do merge e busca de
commits que citam `#N`. Controle reserva: pypa/pipx #2041 (+60/−2, 4 arq., nenhuma menção).

## Shortlist (os 10 melhores, em ordem)

1. **aws-sdk-go-base #1496 → #1503**: corrupção real entre requisições, o PR do fix diz "The PR #1496 introduced a bug", teste unitário em Go puro, módulo pequeno.
2. **sigstore #2355 → #2410**: bug de criptografia claro (r‖r), link explícito com versões, teste de ida e volta num módulo Go próprio.
3. **django #21254 → #22064**: intro de 27 linhas, link "Regression in bdbda29c3e" no commit, teste curto com SQLite.
4. **celery #10646 → #10834**: crash (IndexError) com reprodução mínima, link explícito, só testes unitários.
5. **django #22039 → #22189**: regex de template, link explícito, dois testes pequenos, roda com `runtests.py`.
6. **black #5610 → #5626**: crash fácil de reproduzir, link "regression from #5610", teste de dados sem dependência.
7. **pipx #2229 → #2350**: perda de dados (apaga o venv), o fix explica a causa no diff do #2229, testes unitários.
8. **connect-go #985 → #1053**: intro de 54 linhas, erro de mapeamento com efeito em retry, link explícito.
9. **cibuildwheel #3017 → #3023**: link "regression introduced in #3017", teste unitário puro.
10. **caddy #8284 → #8400**: título do fix diz "regression from #8284", resposta truncada é comportamento grave; teste depende de tempo (checar flakiness).

## Reservas (promover se houver perda na prova)

- celery #9604 → #10626: "Fixes a regression in #9604 since `sig.tasks` may be a tuple." (intro +46/−4).
- celery #10769 → #10818 (DST no Beat, intro +407/−13) e #10504 → #10612 (compressão no Redis, teste unitário com mock).
- scrapy/w3lib #288 → #332: "Fix some regressions introduced in #288" (intro +40/−2).
- pydantic #13573 → #13690: "Unreleased regression from #13573" (MutableSequence; intro +243/−265 inclui `uv.lock`).
- pydantic-settings #1089 → #1097: link explícito, mas o fix substitui os testes do intro e saiu 5 min depois.
- django #21982 → #22322: "Regression in 0804aed320" (intro +494/−45, 15 arq.; mesmo código do caso 10).
- kubernetes-sigs/karpenter #3633 → #3653: "returns NodeClaimNotFound as before #3633"; teste Ginkgo com fake client.
- kubernetes-sigs/kueue #19173 → #19393: "Fixes a regression from #19173"; caso de tabela em `workload_test.go`.
- go-gitea/gitea #38706 → #38728: "The regression was introduced in PR #38706"; testes do gitea podem exigir fixtures de banco.
- sympy #30882 → #30986: "Corrects an overgeneralization introduced in #30882"; fix grande (+258/−158).
- nats-server #8451 → #8949: link explícito, mas o fix muda `server.go`, que o intro não tocou (só o teste coincide).
- black #5237 → #5650 e pypa/packaging #1439 → #1492: o link existe, mas não fica claro se o defeito nasceu no diff do PR.
- python/mypy #21982 → #21984: link explícito, mas o intro tem 878 linhas e 17 arquivos (acima do limite), e mypyc exige compilador C.

## Rejeitados

- pallets/click #3818 → #3829: o "fix" é só documentação.
- pypa/pip #14157 → #14161: só adiciona testes, não há bug.
- pypa/virtualenv #3430 → #3676: "restriction introduced in #3430", mas o defeito do processo filho parece anterior.
- agronholm/apscheduler #1138 → #1143: é backport do próprio fix, não correção.
- aio-libs/aiohttp #13226 → #13297: revert de workflow de release, sem teste.
- labstack/echo #3133 → #3132: backport para v4, não correção.
- open-telemetry/opentelemetry-go #9181 → #9203: estende o recurso a outros exporters, não corrige bug do #9181.
- google/adk-go #2120 → #2393: só "Related"; amplia a recuperação de panic.
- kubernetes-sigs/metrics-server #1890 → #1898: mudança só em teste e2e.
- kubernetes-sigs/kueue #16994 → #19329: o fix só cita a checagem do #16994; não atribui o bug a ele.
- caddyserver/caddy #8027 → #8269: cita o #8027 só para preservar o comportamento; o vazamento parece anterior.
- charmbracelet/crush #3328 → #3359 e #3678 → #3708: licença FSL-1.1, não é aberta.
- hashicorp/terraform-provider-aws #48729 → #49340: os testes de aceitação exigem AWS.
- hashicorp/consul-k8s #5683 → #5844 e #5814 → #5845 (MPL-2.0): não avaliados a fundo; os testes de ACL parecem exigir servidor Consul de teste (inferido).
- prometheus/common #894 → #966: intro com 1.273 linhas.
- helm/helm #32056 → #32217 e redis/go-redis #3842 → #3936: intro mergeado em 11/06/2026, antes da janela.
- bufbuild/protovalidate-go #316 → #325 e kubernetes-sigs/controller-runtime #3515: fix de junho/maio de 2026, intro anterior à janela.
- django (vários "Regression in <sha>" de 2026): intro antes de 01/07 (ex.: 856c915326, 0c634de4e6, 087bb9e8f3, 4cecf30395).
- django d3954c9813 e c896b3e536: o intro é commit de release de segurança (CVE), sem PR público.
- python/mypy #22097 → #22098: melhoria de desempenho, não regressão.
- sympy #30037 → #30144: sem ligação de regressão.
- containerd #13799 → #14119 e pydantic #13539 → #13547: reverts sem teste de regressão.
- prometheus/node_exporter #3795, kubernetes-sigs/kueue #18307, hashicorp/terraform-provider-azurerm #33087: CI, release ou testes em massa, não bug de comportamento.

## O que foi verificado e o que foi inferido

- **Verificado na API**: números de PR, datas de merge, SHAs de merge, primeiro pai do commit de merge (usado como
  `intro_base_sha`), tamanhos, listas de arquivos e sobreposição, nomes de teste (tirados dos patches; classes Python
  conferidas no arquivo do commit do fix), licenças e as citações em `link_evidence`.
- **Inferido**: que o teste de regressão falha no head do intro e passa depois do fix; a dificuldade; os comandos de teste;
  nos casos 5 (virtualenv), 6 (tox) e 20 (grpc-go), que o defeito vem do diff do próprio PR (ligação implícita ou feita
  pelo autor da issue).
- **Atenção na prova**: no caso 15 o código do fix está no #1503 e os testes no #1502; no caso 19 o arquivo de teste é novo
  e precisa ser copiado para o head do intro; os casos 16 e 17 são encadeados (o fix do 16 é o intro do 17); os casos 14 e
  17 dependem de tempo ou de corrida e devem rodar com `-count`.

## Revisão externa de 29/11 (colada pelo Francisco) e protocolo de prova

Conferido por mim na API antes de mudar:
1. **sigstore #2355:** o teste `TestVerifySignatureECFixedWidthEncoding` mistura a regressão com um defeito anterior. O
   preenchimento com zeros de r e s já faltava antes da PR (em `b34fd13`, `signer.go` junta `r.Bytes()` e `s.Bytes()` sem
   largura fixa). A regressão da PR é r duplicado no lugar de s. **Prova:** uma checagem adaptada, com r e s distintos e de
   largura completa; o padding vira defeito anterior, testado à parte e fora do gabarito desta PR.
2. **connect-go #985:** `TestWriteSenderClientDisconnected` não prova o defeito: a PR só mexeu em `connecthttp/error.go` e
   `internal/memhttp/listener.go`, e `writeSender.Send` já devolvia o erro bruto antes dela. **Prova:** `TestConnectionReset`
   (lado do cliente, `client_ext_test.go`).
3. **aws-sdk-go-base #1496:** os testes dependem de o segundo `Get()` do `sync.Pool` devolver o mesmo buffer, o que o Go não
   garante. **Prova com repetições** (`-count=N`, N fixado antes), registrando a taxa de falha em cada estado.

**Prova em três estados, para todo caso de bug** (substitui "falha antes da correção e passa depois", que admitiria
defeitos antigos):
- **base** (o commit antes da PR) → o teste **passa**; se a função testada não existia antes, registrar "não se aplica"
  com o motivo;
- **PR** (o merge da PR) → o teste **falha pelo motivo esperado** (conferir a mensagem ou a asserção, não só o código de saída);
- **PR + correção** (a mesma árvore com a correção aplicada) → o teste **passa**.
Toda adaptação (teste copiado, valores trocados, import ajustado) fica registrada. Testes de tempo ou corrida rodam com
repetições nos três estados. Tudo em container Docker no Mac, sem rede depois de instalar as dependências.
