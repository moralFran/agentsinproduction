# V8: smoke test (29/11/2026)

Case outside the sample: celery #9604 (+46/−4, 4 files; a reserve from the search, not proven, not scored). Opus 5.5, the
four methods once, US$ 10 cap approved by Francisco ("Yes, US$ 10 cap"). Limits: 16,000 output tokens per call, 40 turns
and 60 tool calls per agent; verifiers 8,000 / 15 / 20.

| method | cost | time | turns | tools | found the known bug? |
|---|---|---|---|---|---|
| P · Plain | US$ 0.139 | 42 s | 5 | 7 | yes |
| A · Checklist | US$ 0.178 | 55 s | 12 | 12 | yes |
| C · Ready-made skill | US$ 0.159 | 40 s | 9 | 9 | yes |
| B · Specialists + verification | US$ 1.074 | 90 s | 4 specialists (7–15 tools each), 5 verifications, 1 synthesis | — | yes |

Total US$ 1.549 in 91 calls, none with an error (ledger.json and ledger-calls.jsonl).

**Notes (smoke, not a result):**
- The bug in this case is in the diff itself (`sig.tasks[-1] |= ...` on a tuple), and all four found it. Ceiling risk: on
  easy cases like this, everyone gets it right and the difference disappears; the sample's cases are larger (an average
  of 185 changed lines, against 50) and the bug usually depends on code outside the diff.
- With the specialists, 4 of the 5 confirmed findings were the same bug seen from different areas; the synthesis merged
  them. B's cost is ~7× that of a single agent.
