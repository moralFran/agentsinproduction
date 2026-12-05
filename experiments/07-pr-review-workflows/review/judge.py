#!/usr/bin/env python3
"""V8 judging with Gemini 4 Hydrogen (Francisco, 29/11), blind to the condition. Stages, in this order (the primary score
first, so a budget stop never leaves it half done):
  1. blind    every final review (P, A, B, C and Codex, 18 cases) gets a shuffled id R01..; the key stays in
              judge/key.json and is never shown to the judge. Absolute paths are stripped from the reports.
  2. norm     each report -> a neutral list of the problems it claims (no judging, nothing added or dropped): style and
              format marks of each method disappear (still only partly blind).
  3. detect   bug cases only: does the list contain the known defect? yes / partial / no (+ which claims). Primary score:
              "yes" only; "partial" is reported apart.
  4. noise    claims NOT matched to the known defect: ALL of them on the 4 controls, then a fixed sample of K=2 per review
              on the bug cases (seeded); each judged confirmed / refuted / inconclusive / maintenance against the PR diff
              and the code around the cited location.
Every call goes through llm.judge_call (same ledger and budget rules). Results are cached per item, so a rerun resumes.
Usage: judge.py [--stage blind|norm|detect|noise|all]
"""
import argparse, json, pathlib, random, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from llm import BudgetExceeded, JudgeOutputError, judge_call        # noqa: E402
from snap import WORK, all_cases                  # noqa: E402
from tools import inside                          # noqa: E402
import paths                                      # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
J = paths.JUDGE  # public copy (05/12): was HERE / "judge"; the run's directory (paths.py)
S = json.load(open(HERE.parent / "cases" / "sample.json"))
CASES = all_cases()
SEED, K = 20261130, 2
PATHS = re.compile(r"(?:" + re.escape(str(WORK)) + r"|\$V08_WORK)/(?:codex/[^/\s]+/repo|snapshots/[^/\s]+/tree)/")   # public copy: was the fixed path


def final_summary(case, cond):
    """The attempt that stands for the review, by the collector's rule (paths.review_state; public copy, 05/12: it was
    the last attempt of any kind when none was good), or None while the review is still pending."""
    state, summary = paths.review_state(case, cond)
    return summary if state != "pending" else None


VOTES = ("claims.json", "detect.json", "noise-sample.json", "noise.json", "noise-audit.json")   # cached by blind id


def blind():
    """Public copy (05/12/2026, second external review of the public copy): the votes are cached by blind id, so the
    key is FROZEN once judging has started. Rerunning blind with the same reviews changes nothing; with a different set
    or different content it refuses (adding one review reshuffles the ids, and the cached votes would then belong to
    other PRs). It also refuses an incomplete set (every case needs P, A, B, C and Codex) and an empty one."""
    items, missing = [], []
    for case in S["bug_cases"] + S["controls"]:
        for cond in ("P", "A", "B", "C"):
            s = final_summary(case, cond)
            if s:
                items.append({"case": case, "condition": cond, "attempt": s["attempt"], "complete": s["complete"],
                              "stop": s["stop"], "report": s["report"]})
            else:
                missing.append(f"{case}/{cond}")
        cx = paths.CODEX_RUNS / f"{case}.json"
        if not cx.exists():
            missing.append(f"{case}/codex")
        if cx.exists():
            c = json.load(open(cx))
            items.append({"case": case, "condition": "codex", "attempt": 1, "complete": c["exit"] == 0,
                          "stop": "end_turn" if c["exit"] == 0 else f"exit {c['exit']}", "report": c["report"]})
    if missing or not items:
        raise SystemExit(f"blind: {len(missing)} of {len(missing) + len(items)} reviews missing ({', '.join(missing[:6])}"
                         f"{' ...' if len(missing) > 6 else ''}): finish the collection before judging")
    random.Random(SEED).shuffle(items)
    J.mkdir(parents=True, exist_ok=True)
    key, reports = {}, {}
    for i, it in enumerate(items, 1):
        rid = f"R{i:02d}"
        key[rid] = {k: it[k] for k in ("case", "condition", "attempt", "complete", "stop")}
        reports[rid] = {"case": it["case"], "report": PATHS.sub("", it["report"] or "")}
    if (J / "key.json").exists():
        if json.load(open(J / "key.json")) == key and json.load(open(J / "reports.json")) == reports:
            print(f"blind: {len(items)} reviews, key unchanged"); return
        started = [f for f in VOTES if (J / f).exists()]
        if started:
            raise SystemExit(f"blind: the reviews changed after judging started ({', '.join(started)} exist): the blind ids "
                             "would point at other reviews and keep their old votes. Judge again in a new, clean V08_RUN_DIR.")
    json.dump(key, open(J / "key.json", "w"), indent=1)                     # never given to the judge
    json.dump(reports, open(J / "reports.json", "w"), indent=1)            # case id kept (needed for the answer key)
    print(f"blind: {len(items)} reviews")


NORM = """You will read a code review of a pull request. List every distinct problem that the review claims about the code:
bugs, risks, missing tests, performance or maintainability issues. Do not judge them, do not add problems, do not merge
distinct problems and do not drop any. Keep the reviewer's own wording where you can, without its formatting. If the
review raises no problem, return an empty list.
Return JSON: {"claims": [{"location": "file:lines, or empty", "claim": "the problem in one or two sentences",
"trigger": "the situation or input that causes it, if the review gives one, else empty", "consequence": "what goes
wrong, if given, else empty", "evidence": "what the reviewer cites as evidence, if given, else empty"}]}

<review>
%s
</review>"""

DETECT = """A pull request introduced a defect that was fixed later. Below are (1) a description of that known defect,
(2) the later fix's diff, which includes a regression test, and (3) a numbered list of problems that one reviewer of the
ORIGINAL pull request reported, before any fix existed. Decide whether the reviewer found the known defect.
- "yes": a reported problem describes the same defect: the same faulty code and mechanism, with a consequence
  consistent with the defect. It need not use the same words or propose the same fix.
- "partial": a reported problem points at the faulty code or mechanism but misses or misstates what goes wrong, or
  only mentions it as a vague risk.
- "no": no reported problem does.
Return JSON: {"verdict": "yes|partial|no", "claim_ids": [numbers of the matching claims], "reason": "one or two sentences"}

<known_defect>
%s
</known_defect>

<fix_diff>
%s
</fix_diff>

<reported_problems>
%s
</reported_problems>"""

NOISE = """A reviewer of a pull request reported the problem below. Using the pull request's diff and the code shown,
classify it:
- "confirmed": the code shown supports it: the situation can happen and leads to the stated problem.
- "refuted": the code shown contradicts it (for example the case is handled, the caller doesn't exist, or the value
  can't be empty).
- "inconclusive": the code shown is not enough to decide.
- "maintenance": a style, structure or cleanup suggestion, not a claim that something behaves wrongly.
Return JSON: {"verdict": "confirmed|refuted|inconclusive|maintenance", "reason": "one or two sentences citing the code"}

<pull_request>
%s
</pull_request>

<diff>
%s
</diff>

<code_at_the_cited_location>
%s
</code_at_the_cited_location>

<reported_problem>
%s
</reported_problem>"""


def ask(review_id, role, prompt, max_out):
    """judge_call with room for thinking: Gemini counts thinking tokens toward maxOutputTokens, and on 01/12 a norm call
    with max 6000 came back cut (R11). If the output is cut (finish MAX_TOKENS), one retry with twice the room; the
    prompt never changes, and both calls are in the ledger."""
    try:
        return judge_call(review_id, role, prompt, max_out=max_out)
    except JudgeOutputError as e:
        if e.finish != "MAX_TOKENS":
            raise
        print(f"  {review_id}: output cut at max {max_out}, retrying with {2 * max_out}", flush=True)
        return judge_call(review_id, role, prompt, max_out=2 * max_out)


def load(name):
    p = J / name
    return json.load(open(p)) if p.exists() else {}


def save(name, d):
    json.dump(d, open(J / name, "w"), indent=1)


def norm():
    reports, out = load("reports.json"), load("claims.json")
    for rid, r in reports.items():
        if rid in out:
            continue
        res = ask(f"judge/norm/{rid}", "judge:norm", NORM % (r["report"].strip() or "(empty report)"), max_out=16000)
        out[rid] = [c for c in res.get("claims", []) if isinstance(c, dict)]
        save("claims.json", out)
    print("norm:", len(out), "reports,", sum(len(v) for v in out.values()), "claims")


def fix_diff(case):
    """The fix's diff as the proof applied it (code and tests; docs/changelog left out), from the proof's clone."""
    import subprocess
    sys.path.insert(0, str(HERE.parent / "proof"))
    res = json.load(open(HERE.parent / "proof" / "results" / f"{case}.json"))
    rd = WORK / "repos" / CASES[case]["repo"].replace("/", "__")
    ex = [":(exclude,glob)**/*.md", ":(exclude,glob)**/*.rst", ":(exclude,glob)docs/**", ":(exclude,glob)**/CHANGES*",
          ":(exclude,glob)**/CHANGELOG*", ":(exclude,glob)changelog.d/**", ":(exclude,glob)newsfragments/**"]
    d = subprocess.run(["git", "diff", res["fix_parent"], res["fix_sha"], "--", ".", *ex], cwd=rd, capture_output=True, text=True).stdout
    return d[:40000] + ("\n[... cut]" if len(d) > 40000 else "")


def known_defect(case):
    c = CASES[case]
    txt = c["bug_summary"]
    if c.get("answer_key_scope"):
        txt += "\nScope of this answer key: " + c["answer_key_scope"]
    return txt


def numbered(claims):
    return "\n".join(f"{i}. [{c.get('location','')}] {c.get('claim','')} Trigger: {c.get('trigger','')} "
                     f"Consequence: {c.get('consequence','')}" for i, c in enumerate(claims, 1)) or "(no problems reported)"


def detect():
    reports, claims, out = load("reports.json"), load("claims.json"), load("detect.json")
    diffs = {}
    for rid, r in reports.items():
        if rid in out or r["case"] not in S["bug_cases"]:
            continue
        diffs.setdefault(r["case"], fix_diff(r["case"]))
        res = ask(f"judge/detect/{rid}", "judge:detect",
                         DETECT % (known_defect(r["case"]), diffs[r["case"]], numbered(claims.get(rid, []))), max_out=8000)
        out[rid] = {"verdict": res.get("verdict"), "claim_ids": res.get("claim_ids") or [], "reason": res.get("reason", "")}
        save("detect.json", out)
    print("detect:", len(out))


def excerpt(case, location):
    tree = WORK / "snapshots" / case / "tree"
    m = re.match(r"\s*([^\s:]+):?L?(\d+)?(?:-L?(\d+))?", location or "")
    f = inside(tree, m.group(1)) if m else None      # public copy (05/12): the path must stay inside the PR's copy
    if f is None:
        return "(no readable file at the cited location)"
    lines = f.read_text(errors="replace").splitlines()
    a = int(m.group(2) or 1); b = int(m.group(3) or a)
    lo, hi = max(1, a - 60), min(len(lines), b + 60)
    if hi - lo > 300:
        hi = lo + 300
    return f"{m.group(1)}\n" + "\n".join(f"{i:>6}  {lines[i-1]}" for i in range(lo, hi + 1))


def noise():
    reports, claims, det, out = load("reports.json"), load("claims.json"), load("detect.json"), load("noise.json")
    rng = random.Random(SEED + 1)
    todo = []
    for rid in sorted(reports):                                 # controls first: all claims; then bug cases: K each
        r = reports[rid]
        idx = [i for i in range(1, len(claims.get(rid, [])) + 1) if i not in (det.get(rid, {}).get("claim_ids") or [])]
        if r["case"] in S["controls"]:
            todo += [(0, rid, i) for i in idx]
        else:
            todo += [(1, rid, i) for i in sorted(rng.sample(idx, min(K, len(idx))))]
    json.dump(sorted(todo), open(J / "noise-sample.json", "w"))          # the fixed sample, written before any vote
    for _, rid, i in sorted(todo):
        k = f"{rid}#{i}"
        if k in out:
            continue
        r, c = reports[rid], claims[rid][i - 1]
        snap = WORK / "snapshots" / r["case"]
        diff = (snap / "pr.diff").read_text(errors="replace")
        res = ask(f"judge/noise/{k}", "judge:noise",
                         NOISE % ((snap / "pr.md").read_text()[:4000], diff[:15000] + ("\n[... cut]" if len(diff) > 15000 else ""),
                                  excerpt(r["case"], c.get("location", "")), json.dumps(c, indent=1)), max_out=8000)
        out[k] = {"verdict": res.get("verdict"), "reason": res.get("reason", "")}
        save("noise.json", out)
    print("noise:", len(out), "of", len(todo))


if __name__ == "__main__":
    paths.require_new_run()  # public copy (05/12): never writes into the archived run (its votes are cached by id)
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", default="all")
    a = ap.parse_args()
    stages = {"blind": blind, "norm": norm, "detect": detect, "noise": noise}
    try:
        for name in (["blind", "norm", "detect", "noise"] if a.stage == "all" else [a.stage]):
            stages[name]()
    except BudgetExceeded as e:
        print("BUDGET STOP:", e)
