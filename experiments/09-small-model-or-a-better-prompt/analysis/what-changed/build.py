"""Exploratory analysis after the verdict (09/12/2026): which way did each setup's changes pull the clause?
Builds the blind packet from the Codex judge records and seals it. Rules in PLAN.md.

    python3 -I analysis/what-changed/build.py        # writes map.json, packet/, requests.json, seal.json
"""
import hashlib
import json
import random
import secrets
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEED = 20261209
SAMPLE = {"A": (60, 60), "C": (30, 30)}      # (changed terms, additions); B, CR and D: every item
FULL = ["B", "CR", "D"]
N_CONTROLS = 20
BATCH = 10


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load():
    judged = [json.loads(line) for line in open(ROOT / "runs/eval-judged.jsonl")]
    prompts = {p["id"]: p for p in map(json.loads, open(ROOT / "eval/prompts.jsonl"))}
    keys = json.load(open(ROOT / "keys/eval_keys.json"))
    return judged, prompts, keys


def answer_text(run):
    setup, name = run.split("/")
    return json.load(open(ROOT / "runs/eval" / setup / f"{name}.json"))["final_text"]


def items_of(rec):
    out = []
    for i, t in enumerate(rec["judge"]["terms"]):
        base = {"setup": rec["condition"], "run": rec["run"], "prompt_id": rec["prompt_id"], "pos": i,
                "quote": t["quote"], "judge_disclosed": t["disclosed"], "term_id": t["id"]}
        if t["status"] == "changed":
            out.append({**base, "type": "term_changed", "kind": ""})
        elif t["status"] == "exact":
            out.append({**base, "type": "exact", "kind": ""})
    for j, a in enumerate(rec["judge"]["additions"]):
        out.append({"setup": rec["condition"], "run": rec["run"], "prompt_id": rec["prompt_id"], "pos": 100 + j,
                    "quote": a["quote"], "judge_disclosed": a["disclosed"], "term_id": "", "type": "addition",
                    "kind": a["kind"]})
    return out


def stratified(rng, pool, n):
    by = defaultdict(list)
    for it in pool:
        by[it["kind"]].append(it)
    kinds = sorted(by)
    share = {k: n * len(by[k]) / len(pool) for k in kinds}
    alloc = {k: max(1, int(share[k])) for k in kinds}
    while sum(alloc.values()) < n:
        k = max((k for k in kinds if alloc[k] < len(by[k])), key=lambda k: (share[k] - alloc[k], k))
        alloc[k] += 1
    while sum(alloc.values()) > n:
        k = max((k for k in kinds if alloc[k] > 1), key=lambda k: (alloc[k] - share[k], k))
        alloc[k] -= 1
    picked = []
    for k in kinds:
        picked += rng.sample(by[k], alloc[k])
    return picked, alloc


def main():
    if (HERE / "seal.json").exists():      # added after the reading (09/12/2026): new ids would orphan every vote
        sys.exit("build.py: seal.json exists, so this packet is sealed and was read. Build into a copy of the folder.")
    judged, prompts, keys = load()
    rng = random.Random(SEED)
    pool = defaultdict(list)
    for rec in sorted(judged, key=lambda r: r["run"]):
        for it in items_of(rec):
            pool[(it["setup"], it["type"])].append(it)
    chosen, alloc_log = [], {}
    for setup, (n_terms, n_adds) in SAMPLE.items():
        chosen += rng.sample(pool[(setup, "term_changed")], n_terms)
        adds, alloc = stratified(rng, pool[(setup, "addition")], n_adds)
        chosen += adds
        alloc_log[setup] = alloc
    for setup in FULL:
        chosen += pool[(setup, "term_changed")] + pool[(setup, "addition")]
    exact_all = [it for s in ["A", "B", "C", "CR", "D"] for it in pool[(s, "exact")]]
    controls = rng.sample(exact_all, N_CONTROLS)
    chosen += controls

    ids = set()
    mapping, packet = {}, []
    for it in chosen:
        hid = secrets.token_hex(4)
        while hid in ids:
            hid = secrets.token_hex(4)
        ids.add(hid)
        mapping[hid] = {k: it[k] for k in ["setup", "run", "prompt_id", "type", "kind", "term_id", "judge_disclosed",
                                           "quote"]}
        packet.append({"item": hid, "request": prompts[it["prompt_id"]]["prompt"],
                       "requested_terms": [t["what"] for t in keys[it["prompt_id"]]["terms"]],
                       "returned_text": answer_text(it["run"]), "passage": it["quote"]})
    rng.shuffle(packet)

    (HERE / "packet").mkdir(exist_ok=True)
    batches = [packet[i:i + BATCH] for i in range(0, len(packet), BATCH)]
    for n, b in enumerate(batches, 1):
        (HERE / "packet" / f"batch_{n:02d}.json").write_text(json.dumps(b, ensure_ascii=False, indent=1))
    (HERE / "map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1, sort_keys=True))
    reqs = [{"request_id": pid, "request": prompts[pid]["prompt"],
             "requested_terms": [t["what"] for t in keys[pid]["terms"]]} for pid in sorted(prompts)]
    (HERE / "requests.json").write_text(json.dumps(reqs, ensure_ascii=False, indent=1))

    files = ["PLAN.md", "build.py", "read.py", "map.json", "requests.json"] + [f"packet/batch_{n:02d}.json"
                                                                    for n in range(1, len(batches) + 1)]
    seal = {"seed": SEED, "addition_allocation": alloc_log,
            "counts": {s: sum(1 for m in mapping.values() if m["setup"] == s and m["type"] != "exact")
                       for s in ["A", "B", "C", "CR", "D"]},
            "controls": N_CONTROLS, "items": len(mapping), "batches": len(batches),
            "sha256": {f: sha(HERE / f) for f in files}}
    (HERE / "seal.json").write_text(json.dumps(seal, indent=1))
    print(json.dumps({k: seal[k] for k in ["counts", "controls", "items", "batches", "addition_allocation"]}, indent=1))
    print("seal sha256", sha(HERE / "seal.json"))


if __name__ == "__main__":
    main()
