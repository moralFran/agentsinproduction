"""The four review methods (V8 draft 3), on the same model, tools, snapshot and cap per review.

P · Plain        one agent; the only instruction is "Review this pull request."
A · Generalist   one agent; a checklist of four areas, evidence for every finding, a fixed report format
B · Specialists  four agents, one per area (the same checklist), in parallel; then one verifier agent per reported
                 finding, which keeps it only if it confirms it in the code; then a synthesis call (no tools) that
                 merges duplicates and writes the report. The fan-out to the four areas is code, not a model.
C · Skill        one agent that follows a ready-made, published review skill as written (ponytail-review, pinned;
                 skills/ponytail-review/); only the input is adapted: the PR comes inline and through view_diff.
Everyone gets the same system prompt (environment and tools only) and the same PR material: repository name, the PR's
title and description as written by its author, and the diff.
"""
import concurrent.futures as cf, json, pathlib, re

from agent import run_agent
from llm import BudgetExceeded, call

HERE = pathlib.Path(__file__).resolve().parent
SKILL = (HERE / "skills" / "ponytail-review" / "SKILL.md").read_text()

SYSTEM = ("You are reviewing a pull request. You work in a read-only copy of the repository at the pull request's head "
          "commit. With your tools you can read files, search the code, list directories and view the pull request's "
          "diff. You cannot run code, tests or commands, and you cannot change anything.")

AREAS = [
    ("correctness", "Correctness and integration: expected behavior, contracts, callers, tests and edge cases."),
    ("security", "Security and data integrity: authorization, untrusted input, data loss and consistency."),
    ("performance", "Performance, concurrency and scalability: the expected load as documented in the repository, contention and real limits."),
    ("maintainability", "Maintainability: simplicity, duplication, abstractions, dead code and testability."),
]

EVIDENCE = ("For every finding, give evidence: the location (file and lines), the concrete situation or input that "
            "triggers it, what goes wrong, and the code you read that shows it. Read the code around the change, not "
            "only the diff. If you can't show a concrete case, don't report it. Reporting nothing is a valid result.")

FORMAT_MD = ("Write your report as a numbered list of findings. For each one give: a short title with the location "
             "(file:lines); the type (bug, security, performance or maintainability); the trigger (the situation or "
             "input that makes it happen); what goes wrong; and the evidence (what you read that shows it). If you "
             "found nothing, write \"No findings\" and what you checked.")

FORMAT_JSON = ("End your answer with a fenced ```json block holding a list of your findings (an empty list if none): "
               '[{"title": "...", "location": "file:lines", "type": "bug|security|performance|maintainability", '
               '"trigger": "...", "consequence": "...", "evidence": "..."}]')


def material(snap):
    meta = json.loads((snap / "meta.json").read_text())
    return (f"Repository: {meta['repo']}\n\nThe pull request's title and description, as written by its author:\n"
            f"<pr>\n{(snap / 'pr.md').read_text().strip()}\n</pr>\n\nThe pull request's diff:\n<diff>\n"
            f"{(snap / 'pr.diff').read_text(errors='replace').rstrip()}\n</diff>")


def _json_block(text, kind):
    """(value, ok): the last fenced json block, parsed and of the expected kind (list or dict); ok=False otherwise."""
    m = re.findall(r"```json\s*(.*?)```", text, re.S)
    if not m:
        return None, False
    try:
        v = json.loads(m[-1])
    except json.JSONDecodeError:
        return None, False
    return (v, True) if isinstance(v, kind) else (None, False)


REQUIRED = ("title", "location", "type", "trigger", "consequence", "evidence")


def _valid_finding(f):
    return isinstance(f, dict) and all(isinstance(f.get(k), str) and f[k].strip() for k in REQUIRED)


def plain(ctx):
    return run_agent(ctx["rid"], ctx["cap"], "plain", SYSTEM, "Review this pull request.\n\n" + ctx["material"],
                     ctx["tools"], ctx["limits"], ctx["log"])


def generalist(ctx):
    checklist = "\n".join(f"{i}. {d}" for i, (_, d) in enumerate(AREAS, 1))
    user = (f"{ctx['material']}\n\nReview this pull request. Check these areas, in this order:\n{checklist}\n\n"
            f"{EVIDENCE}\n\n{FORMAT_MD}")
    return run_agent(ctx["rid"], ctx["cap"], "generalist", SYSTEM, user, ctx["tools"], ctx["limits"], ctx["log"])


def skill(ctx):
    system = (SYSTEM + "\n\nThe user has loaded the following skill for this task. Follow it as written.\n"
              f'<skill name="ponytail-review">\n{SKILL.strip()}\n</skill>')
    return run_agent(ctx["rid"], ctx["cap"], "skill", system, "Review this pull request.\n\n" + ctx["material"],
                     ctx["tools"], ctx["limits"], ctx["log"])


def specialists(ctx):
    def one(area):
        name, desc = area
        user = (f"{ctx['material']}\n\nReview this pull request, focusing on one area: {desc} You see the whole change "
                "and can follow it anywhere in the repository; if you find a clear problem outside your area, report "
                f"it too.\n\n{EVIDENCE}\n\n{FORMAT_JSON}")
        r = run_agent(ctx["rid"], ctx["cap"], f"specialist:{name}", SYSTEM, user, ctx["tools"], ctx["limits"], ctx["log"])
        v, ok = _json_block(r["text"], list)
        # external review of 29/11: a list of strings or numbers, or findings missing fields, is NOT a clean report
        ok = ok and all(_valid_finding(f) for f in v)
        r["area"], r["parsed"] = name, ok
        r["findings"] = [dict(f, area=name) for f in (v or [])] if ok else []
        return r

    with cf.ThreadPoolExecutor(4) as ex:
        spec = list(ex.map(one, AREAS))
    found = [f for r in spec for f in r["findings"]]

    def verify(i_f):
        i, f = i_f
        user = (f"{ctx['material']}\n\nAnother reviewer reported this possible problem in the pull request:\n"
                f"<finding>\n{json.dumps(f, indent=1)}\n</finding>\n\nCheck whether it is real. Read the code it points "
                "to and follow the callers and the data. Confirm it only if the situation it describes can really "
                "happen in this code and leads to the stated wrong result. End your answer with a fenced ```json "
                'block: {"verdict": "confirmed" | "refuted" | "uncertain", "reason": "..."}')
        r = run_agent(ctx["rid"], ctx["cap"], f"verifier:{i}", SYSTEM, user, ctx["tools"], ctx["vlimits"], ctx["log"])
        v, ok = _json_block(r["text"], dict)
        verdict = v.get("verdict") if ok else None
        if not r["complete"] or verdict not in ("confirmed", "refuted", "uncertain"):
            verdict = "incomplete"                 # cut, out of budget or unreadable: NOT a refutation
        return {"finding": f, "verdict": verdict, "reason": (v or {}).get("reason", ""), "stop": r["stop"], "parsed": ok,
                "turns": r["turns"], "tool_calls": r["tool_calls"], "skipped": r["skipped_tool_calls"], "limited": r["limited"]}

    with cf.ThreadPoolExecutor(8) as ex:
        checked = list(ex.map(verify, enumerate(found)))
    kept = [c for c in checked if c["verdict"] == "confirmed"]
    # external review of 29/11: an unfinished specialist or verifier must not turn into "No findings"
    incomplete = ([f"specialist {r['area']}: stop {r['stop']}" for r in spec if not r["complete"]]
                  + [f"specialist {r['area']}: no readable json list" for r in spec if r["complete"] and not r["parsed"]]
                  + [f"verifier {i}: stop {c['stop']}, parsed {c['parsed']}" for i, c in enumerate(checked) if c["verdict"] == "incomplete"])
    ctx["extra"].update({"specialists": [{"area": r["area"], "stop": r["stop"], "complete": r["complete"], "parsed": r["parsed"],
                                          "limited": r["limited"], "turns": r["turns"], "tool_calls": r["tool_calls"],
                                          "findings": len(r["findings"])} for r in spec],
                         "verified": [{"title": c["finding"].get("title"), "area": c["finding"].get("area"),
                                       "verdict": c["verdict"], "reason": c["reason"], "stop": c["stop"], "turns": c["turns"],
                                       "tool_calls": c["tool_calls"], "limited": c["limited"]} for c in checked],
                         "incomplete_reasons": incomplete})
    # every stage counts (external review of 29/11): specialists + verifiers (+ the synthesis turn, added below)
    tool_calls = sum(r["tool_calls"] for r in spec) + sum(c["tool_calls"] for c in checked)
    skipped = sum(r["skipped_tool_calls"] for r in spec) + sum(c["skipped"] for c in checked)
    turns = sum(r["turns"] for r in spec) + sum(c["turns"] for c in checked)
    limited = any(r["limited"] for r in spec) or any(c["limited"] for c in checked)

    def res(text, stop, error, synth_turns=0):
        stop = "incomplete" if (incomplete and stop == "end_turn") else stop
        return {"text": text, "stop": stop, "complete": stop == "end_turn", "turns": turns + synth_turns,
                "tool_calls": tool_calls, "skipped_tool_calls": skipped, "limited": limited, "error": error}

    if not kept:
        if incomplete:
            return res("INCOMPLETE REVIEW: no confirmed findings, but not every specialist or verifier finished: "
                       + "; ".join(incomplete), "incomplete", None)
        return res("No findings. The specialists' reports had no finding that the verification confirmed.", "end_turn", None)
    items = json.dumps([dict(c["finding"], verification=c["reason"]) for c in kept], indent=1)
    user = (f"Pull request: {(ctx['snap'] / 'pr.md').read_text().splitlines()[0].lstrip('# ')}\n\nThese findings were "
            f"reported by area reviewers and confirmed by a verifier:\n<findings>\n{items}\n</findings>\n\nMerge the "
            "findings that describe the same underlying problem, keep every distinct problem once, and don't add "
            f"anything new. {FORMAT_MD}")
    try:
        msg = call(ctx["rid"], ctx["cap"], "synthesis", system=[{"type": "text", "text": SYSTEM}],
                   messages=[{"role": "user", "content": user}], max_tokens=ctx["limits"]["max_tokens"],
                   thinking={"type": "adaptive"})
        text = "\n".join(b.text for b in msg.content if b.type == "text").strip()
        ctx["log"].append({"role": "synthesis", "user": user, "text": text, "stop": msg.stop_reason})
        return res(text, msg.stop_reason, None, synth_turns=1)
    except BudgetExceeded as e:                       # the confirmed findings are the report, unmerged, and incomplete
        return res(items, "budget", str(e))


CONDITIONS = {"P": plain, "A": generalist, "B": specialists, "C": skill}
