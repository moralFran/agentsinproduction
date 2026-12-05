#!/usr/bin/env python3
"""V8, post-unblinding audit (01/12; external review pasted by Francisco: "auditoria dos inconclusivos com contexto
completo, preservando os votos originais"). Re-judges ONLY the noise votes that came back "inconclusive", with the same
judge (gemini-4-hydrogen), the same rubric (judge.NOISE) and the same ledger rules, but with EXPANDED (not full)
context; each file is capped at FILE_CAP characters and the package at TOTAL_CAP, which cut 10 of the 32 packages
(external review of 01/12: in R75#2 the SecretStr tests, after line 4392, were left out):
  - the PR's whole diff (the original stage cut it at 15,000 characters);
  - the whole file of EVERY location the claim cites (the original stage showed ~60 lines around the first one only);
  - for a claim with no resolvable location, every file the PR changed (the original stage showed nothing).
The original votes stay in judge/noise.json untouched; the audit goes to judge/noise-audit.json and is reported apart,
labelled as done after the key was opened.
"""
import json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from judge import NOISE, ask, check_noise        # noqa: E402
from llm import BudgetExceeded                   # noqa: E402
from snap import WORK                            # noqa: E402
from tools import inside                         # noqa: E402
import paths                                     # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
J = paths.JUDGE  # public copy (05/12): was HERE / "judge"
FILE_CAP, TOTAL_CAP = 120_000, 300_000


def changed_files(diff):
    return [m.group(1) for m in re.finditer(r"^diff --git a/(\S+) b/\S+", diff, re.M)]


def resolve(tree, token, changed):
    if inside(tree, token):                          # public copy (05/12): every read must stay inside the PR's copy
        return token
    cands = [c for c in changed if (c.endswith("/" + token) or c == token) and inside(tree, c)] or \
            [str(q.relative_to(tree)) for q in tree.rglob(pathlib.Path(token).name)
             if str(q).endswith(token) and inside(tree, q.relative_to(tree))]
    return cands[0] if len(cands) == 1 else (cands[0] if cands and cands[0] in changed else None)


def context(case, location):
    snap = WORK / "snapshots" / case
    tree, diff = snap / "tree", (snap / "pr.diff").read_text(errors="replace")
    changed = changed_files(diff)
    tokens = re.findall(r"([\w./-]+\.(?:go|py|rs|js|ts|java|c|h|txt|md|toml|cfg|ini|yaml|yml|json|rst))", location or "")
    files = []
    for t in tokens:
        r = resolve(tree, t, changed)
        if r and r not in files:
            files.append(r)
    how = "cited"
    if not files:
        files, how = [c for c in changed if inside(tree, c)], "changed"
    out, total = [], 0
    for f in files:
        txt = inside(tree, f).read_text(errors="replace")
        body = "\n".join(f"{i:>6}  {ln}" for i, ln in enumerate(txt.splitlines(), 1))[:FILE_CAP]
        if total + len(body) > TOTAL_CAP:
            out.append(f"=== {f} (left out: context cap reached)"); continue
        out.append(f"=== {f}\n{body}"); total += len(body)
    return diff, "\n\n".join(out) or "(no readable file)", how, files


def main():
    noise, claims, reports = (json.load(open(J / f)) for f in ("noise.json", "claims.json", "reports.json"))
    path = J / "noise-audit.json"
    out = json.load(open(path)) if path.exists() else {}
    todo = sorted(k for k, v in noise.items() if v["verdict"] == "inconclusive")
    for k in todo:
        if k in out:
            continue
        rid, i = k.split("#")
        case, c = reports[rid]["case"], claims[rid][int(i) - 1]
        diff, code, how, files = context(case, c.get("location", ""))
        pr = (WORK / "snapshots" / case / "pr.md").read_text()[:4000]
        try:
            res = ask(f"judge/noise-audit/{k}", "judge:noise-audit", NOISE % (pr, diff, code, json.dumps(c, indent=1)), 8000,
                      check=check_noise)                                      # public copy (05/12): schema checked
        except BudgetExceeded as e:
            print("BUDGET STOP:", e); break
        out[k] = {"original": noise[k]["verdict"], "verdict": res.get("verdict"), "reason": res.get("reason", ""),
                  "context": how, "files": files}
        json.dump(out, open(path, "w"), indent=1)
        print(k, case, noise[k]["verdict"], "->", res.get("verdict"), f"({how}: {len(files)} files)", flush=True)
    print("audit:", len(out), "of", len(todo))


if __name__ == "__main__":
    paths.require_new_run()  # public copy (05/12): never writes into the archived run
    main()
