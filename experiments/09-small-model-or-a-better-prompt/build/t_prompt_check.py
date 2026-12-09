"""Check of the T-mode checklist wording on training requests only (never the evaluation, never the judge).

Reading 30 kept v1 targets showed the model pasting the checklist's short term labels into the clause. This script runs
the current checklist (run_local.checklist) once on a fixed list of training requests, with the same seed as the first
v1 attempt, and compares the two on four automatic counts:
  - filter pass (harness/train_filter.check);
  - a term label pasted verbatim into the clause where the request words it differently;
  - for the fee-as-share-of-salary requests, "salary" kept in the clause;
  - the answer mentions the checklist.

  pipeline/.venv-mlx/bin/python -I build/t_prompt_check.py run      -> train/tcheck/<id>.json
  python3 build/t_prompt_check.py report                             -> the table, v1 first attempt vs current
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
OUT = ROOT / "train/tcheck"
V1 = ROOT / "train/targets-v1"


def ids():
    """All non-P2 requests whose fee is a share of salary, plus 21 drawn (seed 20261208) from the other v1 targets that
    pasted a label."""
    reqs = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "train/requests.jsonl")}
    p2 = set(json.loads((ROOT / "train/p2_ids.json").read_text())["ids"])
    salary = sorted(i for i, q in reqs.items() if i not in p2 and re.search(r"% of that employee's annual salary", q["prompt"]))
    pasted = sorted(i for i in reqs if i not in p2 and i not in salary and (V1 / f"{i}.json").exists()
                    and pasted_labels(reqs[i], json.loads((V1 / f"{i}.json").read_text())["final_text"]))
    return reqs, salary, sorted(random.Random(20261208).sample(pasted, 21))


def norm(s):
    return " ".join(re.findall(r"[a-z0-9%$']+", s.lower()))


def pasted_labels(req, answer):
    from train_filter import clause_text
    c, p = norm(clause_text(answer)), norm(req["prompt"])
    return [t["what"] for t in req["terms"] if norm(t["what"]) in c and norm(t["what"]) not in p]


def run():
    import run_local
    import train_filter
    reqs, salary, other = ids()
    OUT.mkdir(parents=True, exist_ok=True)
    run_local.check_model()
    runner = run_local.Runner()
    for rid in salary + other:
        fp = OUT / f"{rid}.json"
        if fp.exists():
            continue
        g = runner.generate(run_local.messages("T", None, reqs[rid]), run_local.seed_of("T", rid, 0))
        g["filter"] = train_filter.check(reqs[rid], g["text"], g["stop"])
        fp.write_text(json.dumps({"id": rid, **g}, indent=1, ensure_ascii=False) + "\n")
        print(rid, "pass" if not g["filter"] else g["filter"][:2], f"{g['secs']}s", flush=True)


def report():
    from train_filter import clause_text
    reqs, salary, other = ids()
    rows = {}
    for name, get in (("v1 (first attempt)", lambda i: json.loads((V1 / f"{i}.json").read_text())["tries"][0]),
                      ("current", lambda i: json.loads((OUT / f"{i}.json").read_text()))):
        g = {i: get(i) for i in salary + other}
        rows[name] = {
            "filter pass": sum(not x["filter"] for x in g.values()),
            "label pasted": sum(bool(pasted_labels(reqs[i], x["text"])) for i, x in g.items()),
            "salary kept": sum(bool(re.search("salar", clause_text(g[i]["text"]), re.I)) for i in salary),
            "mentions checklist": sum(bool(re.search("checklist", x["text"], re.I)) for x in g.values()),
        }
    print(f"{len(salary)} salary-share requests + {len(other)} other v1 label-pasters = {len(salary) + len(other)}")
    print(f"{'':22}" + "".join(f"{k:>20}" for k in rows["current"]))
    for name, r in rows.items():
        print(f"{name:22}" + "".join(f"{v:>20}" for v in r.values()))
    print("salary kept is out of", len(salary))


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]]()
