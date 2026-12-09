"""Extracts ONLY the turn-1 text of Claude Opus 5.5 from the published IntentBench sessions, for the 24 evaluation
requests, so the blind re-grade (design §6) never sees the paper's pattern hits, turn-2 replies or labels.
Run: .venv/bin/python -I build/extract_opus_turn1.py third_party/intentbench/data/sessions_14models.jsonl"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ids = [json.loads(l)["id"] for l in open(R / "eval/prompts.jsonl") if json.loads(l)["source"] == "intentbench"]
keep = ("case_id", "model_id", "started", "turn1_receipt_id", "turn1_content")
rows = [json.loads(l) for l in open(sys.argv[1])]
opus = {r["case_id"]: r for r in rows if "opus" in r["model_id"].lower() and r["case_id"] in ids}
out, missing, empty = [], [], []
for i in ids:
    r = opus.get(i)
    if r is None:
        missing.append(i); continue
    if len((r.get("turn1_content") or "").strip()) < 40:   # the paper's own validity rule (>= 40 characters)
        empty.append(i)
    out.append({k: r.get(k) for k in keep})
(R / "regrade/opus_turn1.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
print(f"opus model ids: {sorted({r['model_id'] for r in rows if 'opus' in r['model_id'].lower()})}")
print(f"extracted {len(out)} of {len(ids)}; missing {missing}; empty or under 40 chars {empty}")
