"""Offline checks of followup_dr.py (amendment 7), with no model and no judge:
  1. generation: DR gets exactly CR's messages and CR's seeds (the same seeds recorded in runs/eval/CR), on the adapter;
     the generation code never opens keys/ or the judge;
  2. scoring, as a dry run in a temporary folder: DR answers are copies of CR's answers with copies of CR's judge
     records, so the judge-only board must give DR = CR exactly; the blind packet, the split/merge/seal and the score go
     through blind_reading's own functions; the key cannot be opened before the seal; the seal is refused after scoring.
The main runs, judge records and sealed reading are only read.
"""
import ast
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
import followup_dr as fd  # noqa: E402
import run_local  # noqa: E402

src = ast.parse((ROOT / "harness/followup_dr.py").read_text())
gen_src = ast.unparse(next(n for n in src.body if isinstance(n, ast.FunctionDef) and n.name == "gen"))
assert "keys" not in gen_src and "judge" not in gen_src and "blind_reading" not in gen_src

tmp = Path(tempfile.mkdtemp(prefix="followup-dr-test-"))
try:
    # 1. generation with a fake runner
    seen = []

    class FakeRunner:
        def __init__(self, adapter=None):
            self.adapter = adapter

        def generate(self, msgs, seed):
            seen.append((msgs, seed, self.adapter))
            return {"text": "x", "stop": "stop", "in": 1, "out": 1, "tps": 1.0, "secs": 0.0, "seed": seed}

    run_local.Runner, run_local.check_model = FakeRunner, lambda: None
    fd.frozen.check = lambda: None
    fd.RUNS = tmp / "gen"
    fd.gen()
    prompts = {json.loads(l)["id"]: json.loads(l)["prompt"] for l in open(ROOT / "eval/prompts.jsonl")}
    assert len(seen) == 120 and len(list((tmp / "gen/DR").glob("*.json"))) == 120
    ad = json.loads((ROOT / "train/ADAPTER.json").read_text())
    for fp in (tmp / "gen/DR").glob("*.json"):
        rec = json.loads(fp.read_text())
        cr = json.loads((ROOT / "runs/eval/CR" / fp.name).read_text())
        pid, rep = rec["prompt_id"], rec["rep"]
        assert rec["calls"][0]["seed"] == cr["calls"][0]["seed"] == run_local.seed_of("CR", pid, rep), fp.name
        assert rec["adapter"]["sha256"] == ad["sha256"]
    for msgs, seed, adapter in seen:
        pid = next(p for p, t in prompts.items() if t == msgs[-1]["content"])
        assert msgs == run_local.messages("CR", prompts[pid]) and adapter == ad["path"]
    print("generation: 120 jobs, CR messages and CR seeds, on the adapter")

    # 2. scoring dry run: DR = copies of CR
    import blind_reading as br
    fd.RUNS, fd.JUDGED, fd.BLIND, fd.BASE = tmp / "runs", tmp / "judged.jsonl", tmp / "blind", tmp
    (tmp / "runs/DR").mkdir(parents=True)
    for fp in (ROOT / "runs/eval/CR").glob("*.json"):
        shutil.copy(fp, tmp / "runs/DR" / fp.name)
    with open(fd.JUDGED, "w") as f:
        for l in open(ROOT / "runs/eval-judged.jsonl"):
            j = json.loads(l)
            if j["condition"] == "CR":
                f.write(json.dumps({**j, "run": "DR/" + j["run"].split("/", 1)[1], "condition": "DR"}) + "\n")
    fd.make()
    try:
        fd.score()
        raise AssertionError("scored before the seal")
    except SystemExit as e:
        assert "not sealed" in str(e)
    br.split(2, fd.BLIND)
    for part in sorted((fd.BLIND / "parts").glob("part-*.jsonl")):
        nn = part.stem.split("-")[1]
        with open(fd.BLIND / "parts" / f"reading-{nn}.jsonl", "w") as f:
            for l in open(part):
                f.write(json.dumps({"bid": json.loads(l)["bid"], "class": "faithful", "drafting_ok": True,
                                    "evidence": [], "reason": "dry run"}) + "\n")
        br.checkpart(nn, fd.BLIND)
    br.merge(fd.BLIND)
    br.seal(fd.BLIND)
    out = fd.score()
    jo = {f"{v['x']} vs {v['y']}": v for v in out["judge_only"]}
    rates = out["rate_primary"]["judge_only"]
    assert rates["DR"] == rates["CR"] and jo["DR vs CR"]["sum_runs"] == 0, (rates, jo["DR vs CR"])
    assert out["rate_primary"]["with_my_corrections"]["DR"] == 100.0       # every read answer marked faithful here
    assert out["status"].startswith(("provisional", "final"))
    try:
        br.seal(fd.BLIND)
        raise AssertionError("sealed after scoring")
    except SystemExit as e:
        assert "already unblinded" in str(e)
    print("scoring dry run: judge-only DR = CR exactly; seal before score and no seal after; status", out["status"][:11])
finally:
    shutil.rmtree(tmp)
print("followup_dr checks passed")
