# V8 · conferência de votos do juiz (amostra fixa, às cegas)

Sorteio com semente 20261201, feito antes de abrir a chave. Nenhum método aparece aqui. Para cada voto: concordo ou
discordo, e por quê, se discordar. Basta responder com o número do item.

## Detecção: o revisor achou o bug conhecido?

### D1 · celery-10646 · voto do juiz: **yes** (alegações [1])

**Bug conhecido:**

A chain made of an empty group followed by an empty chain raises IndexError on freeze/apply_async instead of returning an empty GroupResult.

**Motivo do juiz:** Claim 1 identifies the exact faulty logic in _chain.prepare_steps() where len(steps) > 1 strips leading empty groups before a trailing empty chain is spliced away, leaving steps empty and causing freeze() to raise IndexError and execution to return None instead of an empty GroupResult.

**Problemas que o revisor apontou** (lista neutra):

1. `` In _chain.prepare_steps(), the len(steps) > 1 check counts the next step as a real one even when it is an empty chain that will be spliced away, causing a regression where the head loop strips every empty group and steps ends up empty.
2. `` In _chain.prepare_steps(), a single-member group that unrolls via head = steps[0] = maybe_unroll_group(head) to a _chain or a group is not normalised again because the loop breaks, sending the unrolled step to the old in-loop splice.
3. `` Chains made only of empty chains still crash because the new group skips are shallow (not task.tasks), while the PR description says empty chains in group/chord headers no longer raise IndexError, which is only true one level deep.
4. `` A generator-backed (_regen) chord header made only of empty chains will hang because self.tasks = regen(tasks2) still yields the empty chains so header.tasks remains truthy, unlike non-generator headers where _freeze_unroll rewrites header.tasks without empty chains.
5. `` group_index numbering differs between _freeze_tasks and _freeze_unroll because _freeze_tasks enumerates before filtering while _freeze_unroll numbers only the tasks it keeps.
6. `` In test_apply_contains_chords_containing_empty_chain, the comment "No header tasks should be applied" overstates what the test checks because patching Signature.apply_async and expecting child_count calls would be satisfied by the body's delay() whether or not header tasks were also applied through another path.
7. `` A test for _chain(group(), chain()) is missing.
8. `` A test for a single-member group wrapping a chain at the head is missing.
9. `` A test for a generator chord header made only of empty chains is missing.
10. `` test_chain_freeze_nested_chain_leading_empty_group_no_clone pins in-place mutation of the inner chain's task args by freeze(), locking in existing mutation behaviour unless intended.
11. `` With clone=True, a nested head chain is cloned by head.clone(), which already clones its tasks, and each task is then cloned again in the main loop.

### D2 · django-22039 · voto do juiz: **yes** (alegações [2])

**Bug conhecido:**

'{%endcomment%}' or '{%endverbatim%}' written without spaces no longer closes the raw block, so the rest of the template is swallowed or a TemplateSyntaxError is raised.

**Motivo do juiz:** Claim 2 directly identifies that `_comment_end_re` and `_verbatim_end_re` use `[^\S\n]+` instead of allowing zero spaces, causing `{%endcomment%}` and `{%endverbatim%}` to not close the raw block, swallowing the rest of the template and raising an unclosed tag error.

**Problemas que o revisor apontou** (lista neutra):

1. `` _raw_start_re requires whitespace after {% and does not accept tags written without inner spaces such as {%verbatim%} or {%comment%}, which the old lexer and parser accepted.
2. `` _comment_end_re and _verbatim_end_re use [^\S\n]+ before endcomment/endverbatim, so they require at least one space and do not accept tags without inner spaces such as {%endcomment%} or {%endverbatim%}.
3. `` The whitespace rules are inconsistent because _raw_end_tag_re() recognises {%verbatim%} and the named-verbatim regex accepts zero spaces, whereas _raw_start_re and the unnamed end regexes require whitespace.
4. `` Making comment and verbatim raw text at the lexer level causes a backwards-incompatible behaviour change because any {% endcomment %} or {% endverbatim %} inside the block now closes it, and this should get a release note.
5. `` The PR has no release notes or docs changes.
6. `` Lexer.verbatim and its __repr__ output are gone, which third-party code that subclasses Lexer may use even though it is internal, and is worth a note in the release notes.
7. `` In create_token(), the token_type_match dict is rebuilt for every tag token in a hot path instead of being a module or class constant.
8. `` The _raw_start_re.search() pre-scan check is an extra second full pass over every template and should be benchmarked against always using _tag_re_split().
9. `` The comment in DebugLexer.tokenize about staying parallel to Lexer.tokenize() is now only half true because Lexer has two code paths.
10. `` Tests are missing for the no-space forms of all four tags ({%verbatim%}, {%endverbatim%}, {%comment%}, {%endcomment%}), each in a template with no other raw opener.
11. `` A test for a nested-closer case, such as {% comment %}{{ "{% endcomment %}" }}{% endcomment %}, is missing to pin down the new semantics.
12. `` A regression test for {% verbatim %} inside {% comment %} is missing.
13. `` Tests running the new templates through both Lexer and DebugLexer are missing, since the two now take different paths.

### D3 · w3lib-291 · voto do juiz: **yes** (alegações [1])

**Bug conhecido:**

http_content_type_encoding() returns None for valid headers when anything follows the charset (e.g. 'text/html;charset=utf-8, text/html'), so decoding falls back to the body's <meta>.

**Motivo do juiz:** Claim 1 points directly to the end boundary check in _HEADER_ENCODING_RE (w3lib/encoding.py:20-25) causing http_content_type_encoding() to return None when content like ', text/html' or '\r' follows the charset. It also identifies the consistent consequence that html_to_unicode falls back to html_body_declared_encoding (<meta>) and other fallbacks.

**Problemas que o revisor apontou** (lista neutra):

1. `w3lib/encoding.py:20-25, tests/test_encoding.py:80, 98, 100` Stricter header regex rejects unquoted charsets it used to accept, despite the "Compatibility" claim, so some headers the function used to handle now return None. The start and end boundary checks remove behaviour, and the new tests lock that removal in.

### D4 · celery-10646 · voto do juiz: **no** (alegações —)

**Bug conhecido:**

A chain made of an empty group followed by an empty chain raises IndexError on freeze/apply_async instead of returning an empty GroupResult.

**Motivo do juiz:** None of the reported problems identify the defect where stripping a leading empty group followed by empty chains leaves `steps` empty in `_chain.prepare_steps`. The reviewer instead raised unrelated issues about one-member group unrolling dropping partial arguments and generator chord headers made of empty chains hanging.

**Problemas que o revisor apontou** (lista neutra):

1. `celery/canvas.py:1203-1213` Head normalisation stops after unrolling a one-member group, so a leading empty chain can still drop the partial args.
2. `celery/canvas.py:1806-1810, 1952-1961, 2326-2342` A generator chord header made only of empty chains now hangs instead of raising.
3. `` No test covers the generator chord header path with empty chains.

### D5 · black-5610 · voto do juiz: **no** (alegações —)

**Bug conhecido:**

Two consecutive statements that each hide a bracket with '# fmt: skip' are glued onto one line (')bar(b  # fmt: skip') and Black fails with an internal error.

**Motivo do juiz:** None of the reported problems identify the defect where _continues_fmt_skip_line lacks a check for statement starts, causing two consecutive '# fmt: skip' statements to be joined onto one line and fail with an internal error. Claim 2 discusses a different issue in _force_standalone_comment_split involving expressions inside real brackets that produce valid code without crashing.

**Problemas que o revisor apontou** (lista neutra):

1. `` The changelog entry describes the wrong fix because #5610 is appended to an existing entry about compound statement headers instead of having its own entry under Stable style.
2. `` The "\n" not in leaf.prefix check doesn't work in _force_standalone_comment_split because the original prefix information is gone by the time it runs, so the check always passes.
3. `` A test is missing where the second hidden part starts on its own line inside real brackets to check that it stays separate.
4. `` _is_hidden_by_fmt_skip's name and docstring disagree because it says it matches code hidden by # fmt: skip or # fmt: off, contradicting its name and the PR description, and # fmt: off blocks are only excluded in the caller for leaf and not for last, leaving unstated whether a # fmt: off region ending in code is meant to be allowed as last.
5. `` The visit_test change relies on an untested tree-layout assumption that a STANDALONE_COMMENT at node.children[0] whose first hidden leaf is if/else must have hidden this node's own keyword, and lacks a test case with the hidden if part inside real brackets to lock in the not any_open_brackets() guard.
6. `` Restoring leaf.prefix = original_prefix after visit_default overwrites whatever generate_comments and whitespace() just set without a one-line comment explaining to the next reader why that is safe today.
7. `` Missing test case for --line-ranges to confirm the line_ranges_selected is None exclusion.
8. `` Missing test case for a # fmt: off region next to a # fmt: skip bracket.
9. `` Missing test case for odd spacing between the two parts, e.g. )  else  (  # fmt: skip, to show the original spacing really is kept.
10. `` The checklist ticks "under --preview", but the change isn't gated and isn't unticked or explained, especially given point 2.

### D6 · tailscale-21359 · voto do juiz: **partial** (alegações [2])

**Bug conhecido:**

The SOCKS5 proxy shuts down the read side after the peer's FIN (fails with ENOTCONN on macOS, and on Linux in TIME_WAIT) and does not close both connections when one direction fails, leaving the other side waiting.

**Motivo do juiz:** Claim 2 points to the same loop in handleTCP waiting for both copy goroutines and notes that it can hang when one direction errors and the other side stays idle, leading to leaked sockets and a graceful FIN instead of closing the connections. However, it attributes the hang to non-HalfCloser connections rather than failing to close both sockets on any read error, and none of the claims identify the ENOTCONN failure from calling CloseRead after receiving a FIN.

**Problemas que o revisor apontou** (lista neutra):

1. `net/socks5/socks5.go:283-285, 296-298` Server half-close result overwrites the copy and client half-close errors.
2. `net/socks5/socks5.go:274-306; net/tsdial/tsdial.go:129-145; net/proxymux/mux.go:152-169` handleTCP waits for both copy directions and can hang or leak when the peer is never half-closed or closed.
3. `net/socks5/socks5_test.go:487-525` TestTCPHalfClose never checks that the client's CloseWrite reaches the backend.
4. `net/socks5/socks5_test.go:487-525` TestTCPHalfClose can panic on Accept failure.

## Ruído: a alegação procede?

### N1 · django-ctl-21754 · voto do juiz: **confirmed**

PR: Fixed #37263 -- Fixed changelist __exact search crashes and over-matching.

**Alegação** (`django/contrib/admin/options.py:L1366-1389`): The PR description promises that raw strings coming back from a form field are checked again with the model field's to_python(), but this check does not exist in the diff.
Gatilho: Take IntegerField(choices=..., blank=True) without null=True and search for "" (two quote marks). · Consequência: TypedChoiceField.clean("") passes because the field is not required and returns "" (its default empty_value), then choice_field__exact="" runs int("") and raises ValueError, which shows as HTTP 500; the commit message and release note also claim protection that does not exist.

**Motivo do juiz:** In django/contrib/admin/options.py (L1366-1389), the diff calls formfield.clean(bit) for TypedChoiceField and formfield.to_python(bit) for other fields without re-checking returned string values via validate_field.to_python() as claimed in the PR description. Searching for '""' unescapes bit to "" (L1357-1358), for which a non-required TypedChoiceField (from IntegerField(choices=..., blank=True) without null=True) returns "" from clean("") instead of raising ValidationError, passing "" into the __exact ORM lookup where int("") raises ValueError.

```
django/contrib/admin/options.py
  1360                  # to the expected type.
  1361                  bit_lookups = []
  1362                  for orm_lookup, validate_field in orm_lookups:
  1363                      if validate_field is not None:
  1364                          formfield = validate_field.formfield()
  1365                          try:
  1366                              if formfield is None:
  1367                                  # Fields like AutoField lack a form field.
  1368                                  value = validate_field.to_python(bit)
  1369                              elif isinstance(formfield, forms.NullBooleanField):
  1370                                  # Allow explicit "None" strings.
  1371                                  formfield = formfields.StrictNullBooleanField()
  1372                                  value = formfield.to_python(bit)
```

### N2 · tailscale-21359 · voto do juiz: **confirmed**

PR: net/socks5: correctly proxy half-closed TCP connections

**Alegação** (``): sysConn and connWithOneByte always satisfy nettype.HalfCloser and fall back to return nil no-ops when the wrapped conn does not support it, contradicting the new HalfCloser doc comment that says to check for a failed cast and handle it.
Gatilho: A wrapped conn does not support half-close. · Consequência: The type assertion in handleTCP succeeds even when half-close does nothing.

**Motivo do juiz:** Both `connWithOneByte` in `net/proxymux/mux.go` and `sysConn` in `net/tsdial/tsdial.go` unconditionally implement `CloseRead` and `CloseWrite` by returning `nil` when the wrapped `net.Conn` does not implement `nettype.HalfCloser`. Consequently, the `nettype.HalfCloser` type assertions in `handleTCP` (`net/socks5/socks5.go`) succeed even when half-closing is a no-op, which conflicts with the `HalfCloser` doc comment in `types/nettype/nettype.go` instructing callers to check for and handle a failed cast.

```
(no readable file at the cited location)
```

### N3 · pydantic-13518 · voto do juiz: **maintenance**

PR: Use constant-time comparison for `SecretStr` and `SecretBytes` types

**Alegação** (`pydantic/types.py:1884-1891, 1928-1935`): Identical __eq__/__hash__ is duplicated in SecretStr and SecretBytes instead of being placed in _SecretField.
Gatilho: Any future change to how secrets are compared, such as fixing the non-ASCII issue. · Consequência: There are two copies that must be kept in sync, and the __hash__ re-declaration repeats _SecretBase.__hash__ only to undo Python implicitly setting __hash__ = None when __eq__ is defined, repeating an easy-to-miss subtlety twice.

**Motivo do juiz:** SecretStr (lines 1884-1891) and SecretBytes (lines 1928-1935) define identical `__hash__` and `__eq__` methods while both inheriting from `_SecretField`. Suggesting moving this duplicated implementation into `_SecretField` is a structural/cleanup suggestion to ease future maintenance rather than a claim of broken behavior.

```
pydantic/types.py
  1878      _inner_schema: ClassVar[CoreSchema] = core_schema.str_schema()
  1879      _error_kind: ClassVar[str] = 'string_type'
  1880  
  1881      def __len__(self) -> int:
  1882          return len(self._secret_value)
  1883  
  1884      def __hash__(self) -> int:
  1885          return hash(self.get_secret_value())
  1886  
  1887      def __eq__(self, other: Any) -> bool:
  1888          if not isinstance(other, self.__class__):
  1889              return False
  1890  
```

### N4 · caddy-ctl-7975 · voto do juiz: **maintenance**

PR: caddy: fix ParseNetworkAddress port-range span off-by-one

**Alegação** (`listeners_port_span_test.go:L1-60`): The new test does not check the parsed ports.
Gatilho: — · Consequência: —

**Motivo do juiz:** At listeners_port_span_test.go:45, the test discards the returned NetworkAddress with `_, err := ParseNetworkAddress(tt.addr)` and only checks `err`; suggesting that it also assert the parsed port fields is a test-improvement suggestion rather than a claim of incorrect behavior.

```
listeners_port_span_test.go
     1  // Copyright 2015 Matthew Holt and The Caddy Authors
     2  //
     3  // Licensed under the Apache License, Version 2.0 (the "License");
     4  // you may not use this file except in compliance with the License.
     5  // You may obtain a copy of the License at
     6  //
     7  //     http://www.apache.org/licenses/LICENSE-2.0
```

### N5 · caddy-8284 · voto do juiz: **inconclusive**

PR: caddyhttp: let handler read deadlines cap the idle read timeout

**Alegação** (``): readDeadlineWriter is allocated on every request, including bodyless ones, because r.Body != nil is always true for server requests.
Gatilho: Bodyless server requests such as GET requests where net/http uses http.NoBody. · Consequência: An allocation happens on every GET request even though there are no body reads to replace the handler's deadline.

**Motivo do juiz:** The diff is truncated before showing where the server installs IdleTimeoutReader and allocates readDeadlineWriter, and no code is shown at the cited location. In the provided diff, readDeadlineWriter is only defined in idletimeout.go and constructed in idletimeout_test.go, so the claimed r.Body != nil check cannot be verified.

```
(no readable file at the cited location)
```

### N6 · grpc-go-9226 · voto do juiz: **inconclusive**

PR: grpc: move different type RPC handling out of underlying stream implementations

**Alegação** (`stream.go:1229-1231 (csAttempt.sendMsg), with stream.go:937-948 and 873-880`): A failed write on unary/server-streaming RPCs finishes the attempt with a nil error, hiding the real status.
Gatilho: A unary or server-streaming RPC whose request Write fails because the server already ended the stream with a non-OK status (for example, an early Unimplemented or auth rejection) or because the connection broke. · Consequência: sendMsg now returns io.EOF. Because the stream status is not OK, withRetry calls retryLocked(a, io.EOF), which runs attempt.finish(toRPCErr(io.EOF)). That call is treated as success: pickResult.Done gets Err=nil, so outlier detection and similar logic count a success; stats.End.Error is nil; the trace logs OK; the later cs.finish(statusErr) cannot correct this because the attempt is already finished; the binary-log ClientMessage entry is no longer written.

**Motivo do juiz:** The diff shows `csAttempt.sendMsg` (`stream.go:1229-1231`) now returns `io.EOF` instead of `nil` on a `Write` error for non-client-streaming RPCs (removing the comment stating `finish` is not called), but the code shown does not include `withRetry` (`stream.go:937-948`), `retryLocked` (`stream.go:873-880`), `csAttempt.finish` (`stream.go:1307-1309`), or `toRPCErr` (`rpc_util.go:1135`). Without seeing those functions, it is not possible to verify from the provided code whether returning `io.EOF` causes the attempt to finish with `nil` and hide a non-OK stream status.

```
stream.go
  1223  		a.mu.Lock()
  1224  		if a.trInfo.tr != nil {
  1225  			a.trInfo.tr.LazyLog(&payload{sent: true, msg: m}, true)
  1226  		}
  1227  		a.mu.Unlock()
  1228  	}
  1229  	if err := a.transportStream.Write(hdr, payld, &transport.WriteOptions{Last: !cs.desc.ClientStreams}); err != nil {
  1230  		return io.EOF
  1231  	}
  1232  	if a.statsHandler != nil {
  1233  		a.statsHandler.HandleRPC(a.ctx, outPayload(true, m, dataLength, payloadLength, time.Now()))
  1234  	}
  1235  	return nil
```

