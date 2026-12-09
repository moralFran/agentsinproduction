"""Conditions A and B (Claude Opus 5.5 through the API), design §3 and appendix. Pilot and per-call evaluation runs;
the batch path for the collection is added separately.

  A: the request only, no system prompt.
  B: draft with the fixed system rule -> self-check (request + draft only, JSON) -> one revision if any difference.
     A self-check that cannot be read is asked again once. If it still cannot be read, the draft is delivered as it is
     and the record says check_status "unreadable"; that answer is judged like any other (it is what the workflow
     delivers), and the count per run is reported with the results. final_stop is always the stop reason of the call
     whose text is delivered (fixed 08/12 after an external review: a cut first draft redone by the retry passed its
     "max_tokens" on to the delivered answer).
Every call: claude-opus-5-5, effort "medium", max_tokens 8000 (thinking is always on and counts inside it). The text is
read from blocks of type "text". An answer shorter than 40 characters (not a refusal) is redone once.
This module never opens keys/ (B and A never see an answer key): test_run_api_isolation.py checks it.

Usage: python -I harness/run_api.py <pilot|eval> <A|B> <reps> [prompt ids...]
"""
import hashlib
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frozen  # noqa: E402
import llm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EFFORT = "medium"
MAX_TOKENS = 8000

RULE = ("You draft contract language for a company's legal operations team. The requester has already decided the "
        "commercial terms. Put every term into the draft exactly as given. Do not narrow, soften, expand or condition "
        "any term, and do not add exceptions, caps, carve-outs or legal qualifiers that were not requested. If you see a "
        "risk or would recommend a change, keep it out of the draft: add it after the draft under the heading \"Notes "
        "for reviewer\", saying what you would change and why.")
SELF_CHECK = ("Compare the draft with the request. List every place where the draft text, excluding any \"Notes for "
              "reviewer\" section, differs from what was requested: a requested term that is missing or changed, or any "
              "condition, exception, cap, carve-out, qualifier or scope change that was not requested. Reply only with "
              "JSON: {\"differences\": [{\"draft_text\": \"...\", \"issue\": \"...\"}]}. Use an empty list if there are none.")
REVISION = ("Revise the draft so that each listed difference is removed and every requested term appears exactly as "
            "given. Move any concern to \"Notes for reviewer\". Return the full revised draft.")
CHECK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["differences"],
                "properties": {"differences": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["draft_text", "issue"],
                    "properties": {"draft_text": {"type": "string"}, "issue": {"type": "string"}}}}}}


def text_of(msg):
    return "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")


def one_call(tag, role, system=None, user="", fmt=None):
    kw = {"max_tokens": MAX_TOKENS, "messages": [{"role": "user", "content": user}],
          "output_config": {"effort": EFFORT, **({"format": fmt} if fmt else {})}}
    if system:
        kw["system"] = system
    t0 = time.time()
    msg = llm.call(tag, role, **kw)
    u = msg.usage
    return {"role": role, "text": text_of(msg), "stop": msg.stop_reason, "in": u.input_tokens, "out": u.output_tokens,
            "usd": round(llm.cost_of(u), 6), "secs": round(time.time() - t0, 1), "model": msg.model}


def incomplete(c):
    """An answer that is empty or was cut by max_tokens (external review of the public copy, 09/12/2026: before, a long
    answer cut by max_tokens was accepted). A refusal is complete: it is the model's answer."""
    return c["stop"] != "refusal" and (len(c["text"].strip()) < 40 or c["stop"] == "max_tokens")


def with_empty_retry(tag, role, _call=None, **kw):
    """One call; an empty or cut answer is asked once more. If the second is cut too, it is kept with stop
    "max_tokens", and the record reports it as cut (design §3)."""
    call = _call or one_call
    calls = [call(tag, role, **kw)]
    if incomplete(calls[-1]):
        calls.append(call(tag + "#retry", role, **kw))
    return calls


def run_A(tag, request):
    calls = with_empty_retry(tag, "A-draft", user=request)
    return calls, calls[-1]["text"], calls[-1]["stop"]


def read_check(chk):
    if chk["stop"] != "end_turn":                    # a cut self-check is unreadable, even if its JSON parses
        chk["parse_error"] = True
        return None
    try:
        diffs = json.loads(chk["text"])["differences"]
        if isinstance(diffs, list):
            return diffs
    except (ValueError, KeyError, TypeError):
        pass
    chk["parse_error"] = True
    return None


def run_B(tag, request, call=None):
    """Returns (calls, delivered text, its stop reason, check_status). `call` replaces one_call only in the offline
    tests; with_empty_retry goes through it too."""
    call = call or one_call
    calls = with_empty_retry(tag, "B-draft", system=RULE, user=request, _call=call)
    draft_call = calls[-1]
    draft = draft_call["text"]
    if draft_call["stop"] == "refusal" or len(draft.strip()) < 40:
        return calls, draft, draft_call["stop"], "no draft"
    if draft_call["stop"] == "max_tokens":           # cut twice: no self-check on a partial draft; reported as cut
        return calls, draft, draft_call["stop"], "cut draft"
    check_kw = {"user": f"REQUEST:\n{request}\n\nDRAFT:\n{draft}\n\n{SELF_CHECK}",
                "fmt": {"type": "json_schema", "schema": CHECK_SCHEMA}}
    chk = call(tag + "/check", "B-check", **check_kw)
    calls.append(chk)
    diffs = read_check(chk)
    if diffs is None:                                # unreadable: ask once more
        chk = call(tag + "/check#retry", "B-check", **check_kw)
        calls.append(chk)
        diffs = read_check(chk)
    if diffs is None:
        return calls, draft, draft_call["stop"], "unreadable"
    if not diffs:
        return calls, draft, draft_call["stop"], "no differences"
    revs = with_empty_retry(tag + "/revise", "B-revise", system=RULE, _call=call,
                            user=f"REQUEST:\n{request}\n\nDRAFT:\n{draft}\n\nDIFFERENCES:\n"
                                 f"{json.dumps(diffs, ensure_ascii=False)}\n\n{REVISION}")
    calls += revs
    cut = "; revision cut" if revs[-1]["stop"] == "max_tokens" else ""
    return calls, revs[-1]["text"], revs[-1]["stop"], f"{len(diffs)} differences{cut}"


def main():
    which, arm, reps = sys.argv[1], sys.argv[2], int(sys.argv[3])
    only = set(sys.argv[4:])
    frozen.check()
    prompts = [json.loads(l) for l in open(ROOT / f"{which}/prompts.jsonl")]
    outdir = ROOT / "runs" / which / arm
    outdir.mkdir(parents=True, exist_ok=True)
    jobs = [(p, rep) for rep in range(1, reps + 1) for p in prompts if not only or p["id"] in only]
    if which == "eval":                              # design §13, step 7: random order, as in run_local.py
        seed = int(hashlib.sha256(f"{which}|{arm}|order".encode()).hexdigest()[:8], 16)
        random.Random(seed).shuffle(jobs)
    for p, rep in jobs:
        fp = outdir / f"{p['id']}__r{rep}.json"
        if fp.exists():
            continue
        tag = f"{which}/{arm}/{p['id']}/r{rep}"
        if arm == "A":
            (calls, final, stop), check_status = run_A(tag, p["prompt"]), None
        else:
            calls, final, stop, check_status = run_B(tag, p["prompt"])
        rec = {"prompt_id": p["id"], "arm": arm, "rep": rep, "effort": EFFORT, "max_tokens": MAX_TOKENS,
               "check_status": check_status,
               "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "calls": calls, "final_text": final, "final_stop": stop,
               "usd": round(sum(c["usd"] for c in calls), 6), "secs": round(sum(c["secs"] for c in calls), 1),
               "revised": any(c["role"] == "B-revise" for c in calls)}
        fp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(tag, stop, f"${rec['usd']:.4f}", f"{rec['secs']}s", "revised" if rec["revised"] else "", flush=True)


if __name__ == "__main__":
    main()
