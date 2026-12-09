"""Behaviour check of D's chosen adapter before the evaluation (design §13, step 6: "check the validation and read
samples"). Added 08/12 because no saved checkpoint beat the untrained base model on validation loss (log 13): the
loss is measured on answers the base model itself sampled, so it is a weak signal of what D was trained to do. This
check measures that behaviour directly, on training-distribution requests D never trained on, never on the evaluation.

Requests: the 34 validation requests of train/sft/valid.jsonl and the 20 P2 requests (held out of training).
Arms: C (base model, request only) and D (base + the adapter in train/ADAPTER.json, request only), both through
run_local.Runner with the same sampling; one answer per request and arm, with the same seed for C and D on a request
(a paired comparison). Each answer goes through the frozen automatic filter (harness/train_filter.py), the same
check that kept D's training targets: required terms present, no deviation phrase, no invented number, a clause, not
cut, no thinking tags. No judge and no evaluation request is involved.

  pipeline/.venv-mlx/bin/python -I build/d_behaviour_check.py run C|D -> train/dcheck/<arm>/<id>.json
  pipeline/.venv-mlx/bin/python -I build/d_behaviour_check.py report  -> pass rates, paired table, failure reasons
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import run_local  # noqa: E402

OUT = ROOT / "train/dcheck"


def request_ids():
    valid = json.loads((ROOT / "train/sft/manifest.json").read_text())["valid_ids"]
    p2 = json.loads((ROOT / "train/p2_ids.json").read_text())["ids"]
    assert not set(valid) & set(p2)
    return [("valid", i) for i in valid] + [("p2", i) for i in p2]


def run(arm):
    assert arm in ("C", "D")
    run_local.check_model()
    ad = run_local.adapter_info() if arm == "D" else None
    runner = run_local.Runner(adapter=ad["path"] if ad else None)
    reqs, _ = run_local.train_requests()
    out = OUT / arm
    out.mkdir(parents=True, exist_ok=True)
    for split, rid in request_ids():
        fp = out / f"{rid}.json"
        if fp.exists():
            continue
        g = runner.generate(run_local.messages(arm, reqs[rid]["prompt"]), run_local.seed_of("dcheck", rid))
        rec = {"id": rid, "split": split, "family": reqs[rid]["family"], "arm": arm,
               "adapter": ad and {"checkpoint": ad["checkpoint"], "sha256": ad["sha256"]}, **g}
        fp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(f"{arm}/{split}/{rid}", g["stop"], f"{g['out']} tok", f"{g['secs']}s", flush=True)


def report():
    import train_filter
    reqs, _ = run_local.train_requests()
    ids = request_ids()
    res = {}
    for arm in ("C", "D"):
        for split, rid in ids:
            r = json.loads((OUT / arm / f"{rid}.json").read_text())
            res[arm, rid] = train_filter.check(reqs[rid], r["text"], r["stop"])
    for split in ("valid", "p2", "all"):
        sel = [rid for s, rid in ids if split in (s, "all")]
        n = len(sel)
        c = sum(not res["C", i] for i in sel)
        d = sum(not res["D", i] for i in sel)
        both = sum(not res["C", i] and not res["D", i] for i in sel)
        only_c = sum(not res["C", i] and bool(res["D", i]) for i in sel)
        only_d = sum(bool(res["C", i]) and not res["D", i] for i in sel)
        print(f"{split:5} n={n:2}  C pass {c:2} ({c / n:.0%})  D pass {d:2} ({d / n:.0%})  "
              f"both {both}  only C {only_c}  only D {only_d}  neither {n - both - only_c - only_d}")
    for arm in ("C", "D"):
        kinds = Counter(k for (a, _), probs in res.items() if a == arm for k in {p.split()[0] for p in probs})
        print(arm, "answers failing for each kind of reason (term, deviation, number, generation=cut, thinking, "
                   "no=no clause):", dict(kinds.most_common()))
    fams = sorted({reqs[i]["family"] for _, i in ids})
    print("by family (C pass/D pass/n):",
          {f: f"{sum(not res['C', i] for _, i in ids if reqs[i]['family'] == f)}/"
              f"{sum(not res['D', i] for _, i in ids if reqs[i]['family'] == f)}/"
              f"{sum(reqs[i]['family'] == f for _, i in ids)}" for f in fams})


if __name__ == "__main__":
    {"run": lambda: run(sys.argv[2]), "report": report}[sys.argv[1]]()
