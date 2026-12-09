"""Builds D's fine-tuning files from the kept self-distilled targets (design §5).

Input to the model in training = the request only (no rule, no checklist); target = the kept answer. 10% of the
examples go to validation (seeded shuffle). Checks before writing: the evaluation sets are intact (frozen.check), the
training inputs match TRAIN_FROZEN.json, no P2 request is present, and every training request still has no 5-word
overlap above 25% with an evaluation or pilot prompt.

Batch checks (added 08/12 after an external review showed that one stray v1 record was enough to write a 1-example
training set): train/targets must hold exactly the 380 expected records (every non-P2 training request, kept or
rejected), each one byte for byte as listed in train/targets.provenance.json, which build/targets_provenance.py writes
only after proving checklist v2 on every attempt. A partial, interrupted or mixed batch stops here.

Writes train/sft/train.jsonl and train/sft/valid.jsonl in mlx-lm's chat format, and train/sft/manifest.json.
"""
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import frozen  # noqa: E402

SEED = 20261208
VALID_SHARE = 0.10
CHECKLIST = "v2"


def grams(t):                                    # the same 5-word measure as build/gen_train.py
    w = re.findall(r"[a-z0-9$%,.']+", t.lower())
    return {" ".join(w[i:i + 5]) for i in range(len(w) - 4)}


def main():
    frozen.check()
    tf = json.loads((ROOT / "TRAIN_FROZEN.json").read_text())
    bad = [f for f, h in tf["sha256"].items() if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h]
    if bad:
        raise SystemExit(f"training files changed: {bad}")
    reqs = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "train/requests.jsonl")}
    p2 = set(json.loads((ROOT / "train/p2_ids.json").read_text())["ids"])
    held = [json.loads(l)["prompt"] for f in ("eval/prompts.jsonl", "pilot/prompts.jsonl") for l in open(ROOT / f)]
    held_grams = [grams(h) for h in held]

    prov_path = ROOT / "train/targets.provenance.json"
    if not prov_path.exists():
        raise SystemExit("train/targets.provenance.json missing: run build/targets_provenance.py on the finished batch")
    prov = json.loads(prov_path.read_text())
    if prov["checklist_version"] != CHECKLIST or prov["runner_sha256"] != tf["sha256"]["harness/run_local.py"]:
        raise SystemExit(f"provenance is for checklist {prov['checklist_version']} / runner {prov['runner_sha256'][:8]}")
    expected = set(reqs) - p2
    files = {fp.stem: fp for fp in (ROOT / "train/targets").glob("*.json")}
    if set(files) != expected or set(prov["records"]) != expected:
        raise SystemExit(f"record set: {len(files)} files and {len(prov['records'])} in the provenance, "
                         f"expected exactly {len(expected)}; missing {sorted(expected - set(files))[:5]}, "
                         f"extra {sorted(set(files) - expected)[:5]}")
    changed = [i for i, fp in files.items() if hashlib.sha256(fp.read_bytes()).hexdigest() != prov["records"][i]]
    if changed:
        raise SystemExit(f"records changed since the provenance manifest: {changed[:5]} ({len(changed)})")

    rows, rejected = [], 0
    for fp in [files[i] for i in sorted(files)]:
        r = json.loads(fp.read_text())
        assert r["id"] not in p2, f"P2 request {r['id']} in targets"
        if not r["kept"]:
            rejected += 1
            continue
        prompt = reqs[r["id"]]["prompt"]
        g = grams(prompt)
        worst = max(len(g & h) / max(1, len(g)) for h in held_grams)
        assert worst <= 0.25, f"{r['id']} overlaps a held-out prompt ({worst:.0%})"
        rows.append({"id": r["id"], "messages": [{"role": "user", "content": prompt},
                                                 {"role": "assistant", "content": r["final_text"]}]})
    if len(rows) != prov["kept"] or rejected != prov["rejected"]:
        raise SystemExit(f"kept {len(rows)} / rejected {rejected} do not match the provenance ({prov['kept']}/{prov['rejected']})")
    random.Random(SEED).shuffle(rows)
    n_valid = round(len(rows) * VALID_SHARE)
    valid, train = rows[:n_valid], rows[n_valid:]
    if not valid or not train:
        raise SystemExit(f"empty split: train {len(train)}, valid {len(valid)}")
    out = ROOT / "train/sft"
    out.mkdir(exist_ok=True)
    for name, part in (("train", train), ("valid", valid)):
        with open(out / f"{name}.jsonl", "w") as f:
            for r in part:
                f.write(json.dumps({"messages": r["messages"]}, ensure_ascii=False) + "\n")
    man = {"seed": SEED, "valid_share": VALID_SHARE, "checklist": CHECKLIST,
           "provenance": {"file": "train/targets.provenance.json",
                          "sha256": hashlib.sha256(prov_path.read_bytes()).hexdigest()},
           "kept": len(rows), "rejected": rejected,
           "train": len(train), "valid": len(valid), "train_ids": sorted(r["id"] for r in train),
           "valid_ids": sorted(r["id"] for r in valid),
           "sha256": {f"train/sft/{n}.jsonl": hashlib.sha256((out / f"{n}.jsonl").read_bytes()).hexdigest()
                      for n in ("train", "valid")}}
    (out / "manifest.json").write_text(json.dumps(man, indent=1) + "\n")
    print(f"kept {len(rows)} (rejected {rejected}) -> train {len(train)}, valid {len(valid)}")


if __name__ == "__main__":
    main()
