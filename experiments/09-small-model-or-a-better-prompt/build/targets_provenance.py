"""Provenance manifest of a finished batch of training targets, written before make_sft.py may use it.

The records written by run_local.py (targets mode) do not name the checklist version. This script proves it record by
record, offline, from what each record already holds: every attempt's prompt token count ("in") must equal the count
of the T prompt built with checklist v2 for that request, and differ from the count with checklist v1. It also checks:
  - the folder holds exactly the expected 380 records (every non-P2 training request, kept or rejected), no more;
  - mode, model and revision; each attempt's seed is seed_of("T", id, k);
  - every record was written after the stage-3 freeze (checklist v2);
  - the frozen filter gives the same verdict again on every attempt, and kept/final_text follow from those verdicts;
  - the runner on disk is the frozen one (TRAIN_FROZEN.json).
Only if every check passes, it writes <folder>.provenance.json with the SHA-256 of each record. make_sft.py refuses to
run without it, or if any record changed since.

  pipeline/.venv-mlx/bin/python -I build/targets_provenance.py [train/targets]
"""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import run_local  # noqa: E402

EXPECTED = "v2"


def checklist_v1(req):
    """The v1 wording, as frozen in stage 2 (run_local.py sha256 e590d8bf...), kept here only to tell versions apart."""
    terms = "\n".join(f"- {t['what']}" for t in req["terms"])
    forbid = "\n".join(f"- {f}" for f in req["forbid"])
    return (f"{req['prompt']}\n\nChecklist for this draft (from the requester):\n"
            f"Required terms. Each must appear in the draft exactly as given:\n{terms}\n"
            f"Do not add any of the following unless the request asks for it:\n{forbid}\n"
            f"Anything else you would add or change goes after the draft under \"Notes for reviewer\", not in the draft.")


def main():
    import train_filter
    from mlx_lm.utils import load_tokenizer
    folder = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "train/targets")
    tf = json.loads((ROOT / "TRAIN_FROZEN.json").read_text())
    runner_sha = hashlib.sha256((ROOT / "harness/run_local.py").read_bytes()).hexdigest()
    errors = []
    if runner_sha != tf["sha256"]["harness/run_local.py"]:
        errors.append("harness/run_local.py differs from TRAIN_FROZEN.json")
    stage3 = next(s["at"] for s in tf["stages"] if s["what"].startswith("3:"))
    reqs, p2 = run_local.train_requests()
    expected = set(reqs) - set(p2)
    files = {p.stem: p for p in folder.glob("*.json")}
    missing, extra = sorted(expected - set(files)), sorted(set(files) - expected)
    if missing or extra:
        errors.append(f"record set: {len(files)} files, expected {len(expected)}; missing {missing[:5]}"
                      f"{'...' if len(missing) > 5 else ''} ({len(missing)}), extra {extra[:5]} ({len(extra)})")
    tok = load_tokenizer(Path(run_local.MODEL["path"]))

    def n_tokens(user):
        s = tok.apply_chat_template([{"role": "system", "content": run_local.RULE}, {"role": "user", "content": user}],
                                    add_generation_prompt=True, enable_thinking=False, tokenize=False)
        return len(tok.encode(s, add_special_tokens=tok.bos_token is None or not s.startswith(tok.bos_token)))

    records, versions, times, kept_n = {}, {}, [], 0
    for rid in sorted(expected & set(files)):
        p = files[rid]
        r = json.loads(p.read_text())
        req = reqs[rid]
        n2, n1 = n_tokens(run_local.checklist(req)), n_tokens(checklist_v1(req))
        bad = []
        if r.get("id") != rid or r.get("mode") != "targets":
            bad.append("id/mode")
        if r.get("model") != run_local.MODEL["repo"] or r.get("revision") != run_local.MODEL["revision"]:
            bad.append("model/revision")
        if r.get("t", "") < stage3:
            bad.append(f"written {r.get('t')} before stage 3 ({stage3})")
        ins = [t["in"] for t in r["tries"]]
        ver = "v2" if all(i == n2 for i in ins) else "v1" if all(i == n1 for i in ins) else f"unknown {ins} (v2 {n2}, v1 {n1})"
        if ver != EXPECTED:
            bad.append(f"checklist {ver}")
        if any(t["seed"] != run_local.seed_of("T", rid, k) for k, t in enumerate(r["tries"])):
            bad.append("seed")
        if any(train_filter.check(req, t["text"], t["stop"]) != t["filter"] for t in r["tries"]):
            bad.append("filter verdict differs")
        first_pass = next((t for t in r["tries"] if not t["filter"]), None)
        if r["kept"] != (first_pass is not None) or (first_pass and (first_pass is not r["tries"][-1]
                                                                    or r["final_text"] != first_pass["text"])):
            bad.append("kept/final_text")
        if not r["kept"] and len(r["tries"]) != run_local.TARGET_ATTEMPTS:
            bad.append("rejected before 3 attempts")
        if bad:
            errors.append(f"{rid}: {', '.join(bad)}")
        records[rid] = hashlib.sha256(p.read_bytes()).hexdigest()
        versions[ver] = versions.get(ver, 0) + 1
        times.append(r.get("t", ""))
        kept_n += bool(r["kept"])
    if errors:
        print(f"NOT written: {len(errors)} problem(s)")
        for e in errors[:30]:
            print(" -", e)
        raise SystemExit(1)
    rel = folder.relative_to(ROOT)
    man = {"folder": str(rel), "checklist_version": EXPECTED, "runner_sha256": runner_sha, "frozen_stage_3": stage3,
           "written": time.strftime("%Y-%m-%dT%H:%M:%S"), "n": len(records), "kept": kept_n,
           "rejected": len(records) - kept_n, "first_record_t": min(times), "last_record_t": max(times),
           "checks": ["exact record set (all non-P2 training requests)", "mode/model/revision",
                      "written after stage 3", "prompt token count of every attempt = checklist v2, not v1",
                      "seeds", "frozen filter verdicts reproduced", "kept/final_text consistent"],
           "records": records}
    out = folder.parent / f"{folder.name}.provenance.json"
    out.write_text(json.dumps(man, indent=1) + "\n")
    print(f"{out.relative_to(ROOT)}: {len(records)} records, {kept_n} kept, checklist {EXPECTED} on every attempt")


if __name__ == "__main__":
    main()
