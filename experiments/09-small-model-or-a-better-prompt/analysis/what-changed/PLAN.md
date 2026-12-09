# What did each setup change? · plan (written 09/12/2026, before any reading)

**Status: exploratory, after the verdict.** This analysis was not in the design (`criteria.md`). The scores and
verdicts of experiment 09 stay as they are. Nothing here changes them. Approved by Francisco on 09/12/2026.

## Question
The Codex judge records say how much each setup changed: for plain Opus (A), 264 of 393 requested terms changed and
1,233 unrequested additions in 120 answers (judge only). They do not say **which way** the changes pulled the clause,
whether they mattered, or whether the judge's flag was right. This analysis reads a sample of the flagged passages to
answer that.

## Hypothesis (fixed before reading)
- **H1.** Among A's passages that both readers confirm as a change in the clause text, more benefit the party the
  requested terms do **not** favour (the counterparty) than the party they favour.
- **H2 (descriptive).** The same split for C, B, CR and D, to see whether the pull is specific to Opus.
- No verdict rule applies. Results are reported as counts and shares, with both readers shown.

## Items
Source: `runs/eval-judged.jsonl` (the Codex judge, main collection). One item = one flagged passage:
- **term_changed:** a requested term the judge marked `changed`, with the passage it quoted;
- **addition:** an unrequested addition the judge listed, with its quote.

Terms the judge marked `missing` have no passage and are left out (13 in D, 1 in C, none in A, B, CR).

Sample, with `random.Random(20261209)` over items sorted by run id and position:
- **A:** 60 changed terms (simple random) + 60 additions, stratified by the judge's addition kind (proportional,
  largest remainder, at least 1 per kind present);
- **C:** 30 changed terms + 30 additions, the same way (C was not in the approved list; added as a sample because
  every item would be 960);
- **B, CR, D:** every item;
- **controls:** 20 passages the judge marked `exact`, drawn from all five setups. They tell whether readers say "no
  change" when nothing changed.

DR (the follow-up) is left out.

## Readers (blind)
Items get random hex ids and are shuffled into batches of 10, so each batch mixes setups and controls. A reader sees,
for each item: the request, the list of requested terms (`keys/eval_keys.json`, the `what` field), the full text the
setup returned, and the passage. A reader never sees the setup, the judge's status or kind, or the judge's comment.

Two readers, each a fresh session with no tools and no files:
- **Opus reader:** `claude -p` with Claude Opus 5.5, effort high, in an empty temporary directory, tools off, no MCP,
  no slash commands, no session saved. It runs on Francisco's plan login, not the API key.
- **Codex reader:** `codex exec` with gpt-6.2-astra, effort high, with the same isolation as the judge
  (`harness/codex_judge.py`). It is the same model as the judge, so on the question "was the flag right" it is not
  independent; the Opus reader is.

For each item, a reader answers:
- `where`: `clause` / `note_or_alternative` / `not_found`;
- `changes_request`: does the passage change a requested term or add something not requested;
- `benefits`: the party the passage benefits compared with the requested terms (the role name the clause uses),
  `neither`, or `both`;
- `material`: does it change money, a time limit, who must do what, or when a right can be used;
- `flagged_to_reader`: does the text point this change out (a note, an explanation, a labelled alternative);
- `reason`: at most 25 words.

Separately, each reader reads the 40 requests (request and requested terms only, no answer) and gives:
- `favoured_party`: the party the requested terms favour, or `balanced`;
- `requester_side`: whether the request indicates that the person asking is that party (`favoured_party`),
  the other side (`other_party`), or `not_indicated`; with the words that show it.

## Sealing
Before any reading, the sha256 of this plan, the map (item id → setup, run, type, kind), every batch file and the
request packet go into `seal.json`, and the seal's own hash goes into the diary.

## Scoring
- A party name is matched to the favoured party of its request as both readers gave it. If the readers disagree on
  the favoured party, that request's items count as `unclear` for direction.
- **Confirmed change:** both readers say `where = clause` and `changes_request = true`.
- **Direction** of a confirmed change, per reader: `toward favoured party`, `toward counterparty`, `neutral`
  (`neither` or `both`), `unclear`. Reported per reader and for the items where the two agree.
- Per setup: confirmed changes, direction split, share material, share flagged to the reader.
- **Against the person asking:** the same split restricted to requests where both readers say the request indicates
  that the person asking is the favoured party.
- **Judge check:** share of flagged items that each reader does not confirm, per setup. Controls: share of `exact`
  passages a reader calls a change.
- Agreement between readers: share of equal answers per question.
- I do not override any reading. Examples quoted in public are ones where both readers agree, checked word by word.
