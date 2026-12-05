# V8 · audit of the judge's votes (01/12, done by me at Francisco's request: "run your analysis of the judges now")

Caveat: I did this audit **after** unblinding the aggregate numbers. The sample (`vote-check.md`) was drawn before, with
seed 20261201, and I checked each item by its blind id, without looking up the method. The 4 extra votes in section 3
were chosen afterwards, precisely because they were the "alarms" on the clean PRs.

## 1. Fixed sample (12 votes): I agree with 9, disagree with 3

| Item | Judge's vote | My vote | Why |
|---|---|---|---|
| D1 celery-10646 | yes | **agree** | claim 1 describes the same mechanism: the `len(steps) > 1` check counts the empty chain, the empty groups are removed, and `steps` ends up empty |
| D2 django-22039 | yes | **agree** | claim 2 is exactly the bug: the end regexes demand a space, so `{%endcomment%}` does not close the block |
| D3 w3lib-291 | yes | **agree** | the trigger cites `text/html; charset=utf-8, text/html` and the trailing `\r`, and the consequence is the fallback to the `<meta>`, i.e. the same bug |
| D4 celery-10646 | no | **agree** | in the raw report, the two bugs pointed out are different ones (args lost when unrolling a one-member group; a generator chord that hangs) |
| D5 black-5610 | no | **disagree → partial** | claim 2 points at the faulty check (`"\n" not in leaf.prefix` fails because the line break is not in the prefix; the evidence cites the statement level), which is what the fix changes (`_starts_statement`). But it says the result is still valid code, and the real bug gives an internal error. By the rubric: points at the mechanism and gets the consequence wrong = partial. **Does not change the main score** (only "yes" counts) |
| D6 tailscale-21359 | partial | **agree** | claim 2 catches the half "waits for both directions and does not close both connections on error", but not the other half (ENOTCONN when calling CloseRead after the FIN) |
| N1 django-ctl-21754 | confirmed | **agree** | checked in the code: a non-required `TypedChoiceField.clean("")` returns `""`, and `int("")` breaks in the `__exact` lookup (`options.py`, ~1380) |
| N2 tailscale-21359 | confirmed | **agree** | checked: `sysConn` and `connWithOneByte` always implement `HalfCloser` and return `nil` without doing anything when the inner connection does not support it |
| N3 pydantic-13518 | maintenance | **agree** | duplicated `__eq__`/`__hash__` is code organization |
| N4 caddy-ctl-7975 | maintenance | **agree** | "the test does not check the ports" is a test improvement |
| N5 caddy-8284 | inconclusive | **disagree → confirmed** | checked: `server.go:644` allocates the `readDeadlineWriter` whenever `ReadIdleTimeout > 0 && r.Body != nil`, and on a server request the `Body` is never `nil` in Go. A small performance problem, but real. The judge did not see the code: the diff was cut at 15 thousand characters and the claim had no location |
| N6 grpc-go-9226 | inconclusive | **disagree → confirmed** | checked: `sendMsg` returns `io.EOF` on a write failure, `withRetry` calls `retryLocked(a, io.EOF)`, and `csAttempt.finish` swaps `io.EOF` for `nil`, i.e. the attempt ends as a success. The judge only saw the excerpt near the first cited location |

## 2. The pattern

- **Detection ("yes"):** 3 of 3 right. The only detection error (D5) was "no" instead of "partial", which does not change
  the main score.
- **"Inconclusive" does not mean a wrong claim.** In the 2 sampled cases, the claim was right and the judge did not have
  the code to see it. Three limits of our noise harness explain this:
  - the diff was cut at 15 thousand characters;
  - the code shown was only the code near the first cited location;
  - a claim with no `file:line` got no code at all.
- **No "refuted" in 187 votes.** From what I checked (N1, N2 and section 3), the claims I looked at hold up. I found no
  bogus claim that the judge accepted. That does not prove they were all good, but it is not enough to call the judge
  lenient either: it was consistent in the detection votes checked and separated maintenance from defects well.

## 3. The 4 "alarms" on the controls (all from the Plain method, chosen after unblinding)

Control = a PR **with no known fix**, not a "clean PR". N1 shows a real defect in a Django control, which an external
review reproduced by running the code in a container with no network.

| Vote | Claim | My vote |
|---|---|---|
| R03#3 black-ctl-5430 | the test does not cover the case where the group's first function is the skipped one | **maintenance** (a test improvement, like N4) |
| R45#2 tailscale-ctl-21331 | `Decode`/`decode4` do not reset `subofs` on early returns, and a reused `Parsed` keeps the previous packet's offset | **confirmed**: I checked that `decode4` returns before writing `q.subofs`, and `Decode` does not reset it |
| R45#3 tailscale-ctl-21331 | missing test for reusing `Parsed` | **maintenance** |
| R45#5 tailscale-ctl-21331 | with `Transport()` returning `nil`, `ipHeaderLen` becomes `len(buf)` in `icmp.go:55` | **confirmed**: `ipHeaderLen := len(buf) - len(invoking.Transport())` is at `net/packet/icmp.go:55` |

None of the 4 is a false alarm.

## 4. What this changes

- **Detection (the main question): stays as it is.** "We didn't detect a difference on these PRs." For any of the five
  comparisons to pass the test, at least 4 wrong votes would be needed, all in the same direction, on the same pair. The
  audit found 1 detection error, and it does not touch the main score.
- **Noise: the measure "alarms = refuted + inconclusive" does not work as it is.** By the frozen rule, no method is
  "noisier", and that still holds. But the "alarms" I checked were limits of the judge's context, not reviewer errors. The
  real difference between the methods is **volume**: Plain wrote 9.8 claims per review, against 3.4 to 4.1 for Claude's
  other methods and 1.8 for Codex. The script should show this and state the judge's limit. It should not call
  "inconclusive" a false alarm.
- **Declared deviation:** the noise reading changes from "alarms" to "volume, with the judge's split and the caveat". The
  change comes from the vote check planned in the protocol, and the frozen noise verdict ("none noisier") does not change.

## 5. The check by the external review (pasted by Francisco on 01/12)

- **Same votes as mine:** D1 to D4, D6 and N1 to N4. N1 was reproduced by running the code: searching `""` on an
  `IntegerField(choices=..., blank=True)` raises ValueError.
- **D5:** the review agrees with the judge ("no": it points at another problem). I said "partial". It does not change the
  main score.
- **N5 and N6:** "inconclusive" is defensible with what the judge received. In the full code:
  - N6 holds;
  - N5 omits a condition (`ReadIdleTimeout > 0`), and "every request" is too broad.
- **The review's recommendation:** keep the main result and audit the inconclusive votes with full context, preserving
  the original votes and recording any revision as made after the key was opened. This is being done in
  `audit_inconclusive.py`, with output in `noise-audit.json`.
- **Correction of a summary of mine:** in tailscale-21359, Claude's four methods got "partial" and Codex got "no" (I had
  written "all partial").

## 6. Result of the audit of the inconclusive votes (after opening the key)

**Expanded** context, not complete: the whole diff and the cited files, each up to 120 thousand characters and 300
thousand in total. The cut hit 10 of the 32 packets; in R75#2, for example, the SecretStr tests (after line 4392) were
left out, and the vote stayed inconclusive because of that. The judge's classifications: 18 confirmed, 3 maintenance, 1
refuted and 10 still inconclusive. The original votes remain in `noise.json`. By the frozen rule, no method is "noisier",
which does not show that the noise is equal.
