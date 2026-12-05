# V8 · auditoria dos votos do juiz (01/12, feita por mim a pedido do Francisco: "roda vc agora sua análise dos judges")

Ressalva: fiz esta auditoria **depois** de desblindar os números agregados. A amostra (`vote-check.md`) foi sorteada
antes, com semente 20261201, e conferi cada item pelo id cego, sem consultar o método. Os 4 votos extras da seção 3
foram escolhidos depois, justamente por serem os "alarmes" nas PRs limpas.

## 1. Amostra fixa (12 votos): concordo com 9, discordo de 3

| Item | Voto do juiz | Meu voto | Por quê |
|---|---|---|---|
| D1 celery-10646 | yes | **concordo** | a alegação 1 descreve o mesmo mecanismo: a checagem `len(steps) > 1` conta a chain vazia, os grupos vazios são retirados, e `steps` fica vazio |
| D2 django-22039 | yes | **concordo** | a alegação 2 é exatamente o bug: as regex de fim exigem espaço, então `{%endcomment%}` não fecha o bloco |
| D3 w3lib-291 | yes | **concordo** | o gatilho cita `text/html; charset=utf-8, text/html` e o `\r` no fim, e a consequência é a volta para o `<meta>`, ou seja, o mesmo bug |
| D4 celery-10646 | no | **concordo** | no relatório bruto, os dois bugs apontados são outros (args perdidos ao desenrolar um grupo de um membro; chord de gerador que trava) |
| D5 black-5610 | no | **discordo → partial** | a alegação 2 aponta a checagem com defeito (`"\n" not in leaf.prefix` falha porque a quebra de linha não está no prefixo; a evidência cita o nível de statement), que é o que a correção mexe (`_starts_statement`). Mas diz que o resultado continua código válido, e o bug real dá erro interno. Pela régua: aponta o mecanismo e erra a consequência = partial. **Não muda a nota principal** (só "yes" conta) |
| D6 tailscale-21359 | partial | **concordo** | a alegação 2 pega a metade "espera as duas direções e não fecha as duas conexões no erro", mas não a outra metade (ENOTCONN ao chamar CloseRead depois do FIN) |
| N1 django-ctl-21754 | confirmed | **concordo** | conferi no código: `TypedChoiceField.clean("")` não obrigatório devolve `""`, e `int("")` quebra no lookup `__exact` (`options.py`, ~1380) |
| N2 tailscale-21359 | confirmed | **concordo** | conferi: `sysConn` e `connWithOneByte` sempre implementam `HalfCloser` e devolvem `nil` sem fazer nada quando a conexão de dentro não suporta |
| N3 pydantic-13518 | maintenance | **concordo** | duplicação de `__eq__`/`__hash__` é organização de código |
| N4 caddy-ctl-7975 | maintenance | **concordo** | "o teste não confere as portas" é melhoria de teste |
| N5 caddy-8284 | inconclusive | **discordo → confirmed** | conferi: `server.go:644` aloca o `readDeadlineWriter` sempre que `ReadIdleTimeout > 0 && r.Body != nil`, e em requisição de servidor o `Body` nunca é `nil` no Go. É um problema pequeno de desempenho, mas é real. O juiz não viu o código: o diff foi cortado em 15 mil caracteres e a alegação não tinha local |
| N6 grpc-go-9226 | inconclusive | **discordo → confirmed** | conferi: `sendMsg` devolve `io.EOF` na falha de escrita, `withRetry` chama `retryLocked(a, io.EOF)`, e `csAttempt.finish` troca `io.EOF` por `nil`, ou seja, a tentativa termina como sucesso. O juiz só viu o trecho perto do primeiro local citado |

## 2. O padrão

- **Detecção ("yes"):** 3 de 3 certos. O único erro em detecção (D5) foi "no" no lugar de "partial", o que não muda a nota
  principal.
- **"Inconclusive" não quer dizer alegação errada.** Nos 2 casos sorteados, a alegação estava certa e o juiz não tinha o
  código para ver. Três limites do nosso harness de ruído explicam isso:
  - o diff ia cortado em 15 mil caracteres;
  - o código mostrado era só o de perto do primeiro local citado;
  - alegação sem `arquivo:linha` não recebia código nenhum.
- **Nenhum "refuted" em 187 votos.** Pelo que conferi (N1, N2 e a seção 3), as alegações que olhei se sustentam. Não achei
  nenhuma alegação furada que o juiz tenha aceitado. Isso não prova que todas eram boas, mas também não basta para chamar
  o juiz de brando: ele foi consistente nos votos de detecção conferidos e separou bem manutenção de defeito.

## 3. Os 4 "alarmes" nos controles (todos do método Plain, escolhidos depois de desblindar)

Controle = PR **sem correção conhecida**, não "PR limpa". O N1 mostra um defeito real num controle do Django, que uma
revisão externa reproduziu executando o código num container sem rede.

| Voto | Alegação | Meu voto |
|---|---|---|
| R03#3 black-ctl-5430 | o teste não cobre o caso em que a primeira função do grupo é a pulada | **maintenance** (melhoria de teste, como o N4) |
| R45#2 tailscale-ctl-21331 | `Decode`/`decode4` não zeram `subofs` nos retornos antecipados, e um `Parsed` reaproveitado fica com o offset do pacote anterior | **confirmed**: conferi que `decode4` retorna antes de gravar `q.subofs`, e `Decode` não o zera |
| R45#3 tailscale-ctl-21331 | falta teste de reaproveitamento de `Parsed` | **maintenance** |
| R45#5 tailscale-ctl-21331 | com `Transport()` devolvendo `nil`, `ipHeaderLen` vira `len(buf)` em `icmp.go:55` | **confirmed**: `ipHeaderLen := len(buf) - len(invoking.Transport())` está no `net/packet/icmp.go:55` |

Nenhum dos 4 é alarme falso.

## 4. O que isso muda

- **Detecção (a pergunta principal): fica como está.** "We didn't detect a difference on these PRs." Para alguma das
  cinco comparações passar no teste, seriam precisos pelo menos 4 votos errados, todos na mesma direção, no mesmo par. A
  auditoria achou 1 erro de detecção, e ele não mexe na nota principal.
- **Ruído: a medida "alarmes = refutadas + inconclusivas" não serve como está.** Pela régua congelada, nenhum método é
  "mais ruidoso", e isso continua valendo. Mas os "alarmes" que conferi eram limites de contexto do juiz, não erro do
  revisor. A diferença real entre os métodos é de **volume**: o Plain escreveu 9,8 alegações por revisão, contra 3,4 a
  4,1 dos outros métodos do Claude e 1,8 do Codex. O roteiro deve mostrar isso e dizer o limite do juiz. Não deve chamar
  "inconclusivo" de alarme falso.
- **Desvio declarado:** a leitura de ruído muda de "alarmes" para "volume, com a divisão do juiz e a ressalva". A mudança
  vem da conferência de votos prevista no protocolo, e o veredito congelado de ruído ("nenhum mais ruidoso") não muda.

## 5. A conferência da revisão externa (colada pelo Francisco em 01/12)

- **Mesmos votos que os meus:** D1 a D4, D6 e N1 a N4. O N1 foi reproduzido executando o código: buscar `""` num
  `IntegerField(choices=..., blank=True)` gera ValueError.
- **D5:** a revisão concorda com o juiz ("no": aponta outro problema). Eu disse "partial". Não muda a nota principal.
- **N5 e N6:** "inconclusive" é defensável com o que o juiz recebeu. No código completo:
  - o N6 se sustenta;
  - o N5 omite uma condição (`ReadIdleTimeout > 0`), e "toda requisição" é amplo demais.
- **Recomendação da revisão:** manter o resultado principal e auditar os votos inconclusivos com contexto completo,
  preservando os votos originais e registrando qualquer revisão como posterior à abertura da chave. Isso está sendo feito
  em `audit_inconclusive.py`, com saída em `noise-audit.json`.
- **Correção de um resumo meu:** no tailscale-21359, os quatro métodos do Claude tiveram "partial" e o Codex teve "no"
  (eu tinha escrito "todos parcial").

## 6. Resultado da auditoria dos inconclusivos (depois de abrir a chave)

Contexto **ampliado**, não completo: diff inteiro e os arquivos citados, cada um até 120 mil caracteres e 300 mil no total.
O corte atingiu 10 dos 32 pacotes; no R75#2, por exemplo, os testes do SecretStr (depois da linha 4392) ficaram de fora,
e o voto continuou inconclusivo por isso. Classificações do juiz: 18 confirmados, 3 manutenção, 1 refutado e 10 ainda
inconclusivos. Os votos originais seguem em `noise.json`. Pela régua congelada, nenhum método é "mais ruidoso", o que não
demonstra que o ruído é igual.
