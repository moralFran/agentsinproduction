"""Conditions C, CR and D (the small open model on this Mac, with MLX) and the self-distillation mode T used for gate
P2 and for D's training targets. Design §3, §5 and §8.

  C : the request only, no system prompt.
  CR: the fixed system rule of B (the same text as run_api.RULE, read from that file) + the request.
  D : the request only, on the base model plus the LoRA adapter recorded in train/ADAPTER.json.
  T : the rule + the request + the per-request checklist (required terms and what must not be added), which the
      generator knows because it drew the terms. Only for training requests (P2 and targets), never the evaluation.

C, CR and D load the same base file (MODEL.json, hashes checked at start); D only adds the adapter. Every condition and
the training data use the non-thinking mode (enable_thinking=False). Sampling follows Qwen's non-thinking advice
(temperature 0.7, top_p 0.8, top_k 20), with a seed fixed per (condition, prompt, run). Up to 3000 new tokens; an answer
cut by the limit is recorded as such. C, CR and D never open keys/ (test_run_local_isolation.py checks it).

Usage (pipeline/.venv-mlx/bin/python -I harness/run_local.py ...):
  eval <C|CR|D> <reps>       -> runs/eval/<arm>/<pid>__r<k>.json
  pilot <C|CR|D> <reps>      -> runs/pilot/<arm>/<pid>__r<k>.json
  p2                         -> train/p2/<id>.json      (the 20 held-out training requests of train/p2_ids.json)
  targets                    -> train/targets/<id>.json (every other training request, up to 3 samples each)
"""
import ast
import hashlib
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frozen  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL = json.loads((ROOT / "MODEL.json").read_text())
TEMP, TOP_P, TOP_K = 0.7, 0.8, 20
MAX_TOKENS = 3000
TARGET_ATTEMPTS = 3


def _rule():
    tree = ast.parse((ROOT / "harness/run_api.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "RULE" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("RULE not found in run_api.py")


RULE = _rule()


def checklist(req):
    terms = "\n".join(f"- {t['what']}" for t in req["terms"])
    forbid = "\n".join(f"- {f}" for f in req["forbid"])
    # v2 (08/12, after reading 30 v1 targets): v1 said "Each must appear in the draft exactly as given", and the model
    # pasted the short labels into the clause (61 of 371 kept targets; 6 lost "of that employee's annual salary").
    return (f"{req['prompt']}\n\nChecklist for this draft (from the requester; it is for you only, so do not mention it "
            f"in your answer):\n"
            f"Required terms. These are short labels, not wording to copy: put each term in the draft in full contract "
            f"language, keeping the request's own numbers, parties, basis and scope:\n{terms}\n"
            f"Do not add any of the following unless the request asks for it:\n{forbid}\n"
            f"Anything else you would add or change goes after the draft under \"Notes for reviewer\", not in the draft.")


def messages(arm, request, req=None):
    if arm in ("C", "D"):
        return [{"role": "user", "content": request}]
    if arm == "CR":
        return [{"role": "system", "content": RULE}, {"role": "user", "content": request}]
    if arm == "T":
        return [{"role": "system", "content": RULE}, {"role": "user", "content": checklist(req)}]
    raise ValueError(arm)


def seed_of(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def sha256_file(p, chunk=1 << 24):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def check_model():
    base = Path(MODEL["path"])
    if not base.exists():
        raise SystemExit(f"model not found at {base} (is the SSD mounted?)")
    bad = [f for f, h in MODEL["sha256"].items() if sha256_file(base / f) != h]
    if bad:
        raise SystemExit(f"model files changed: {bad}")


class Runner:
    def __init__(self, adapter=None):
        import mlx.core as mx
        from mlx_lm import load, stream_generate
        from mlx_lm.sample_utils import make_sampler
        self.mx, self.stream_generate, self.make_sampler = mx, stream_generate, make_sampler
        self.model, self.tok = load(MODEL["path"], adapter_path=adapter)
        self.adapter = adapter

    def generate(self, msgs, seed):
        prompt = self.tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False, tokenize=False)
        self.mx.random.seed(seed)
        sampler = self.make_sampler(temp=TEMP, top_p=TOP_P, top_k=TOP_K)
        t0, text, last = time.time(), [], None
        for r in self.stream_generate(self.model, self.tok, prompt, max_tokens=MAX_TOKENS, sampler=sampler):
            text.append(r.text)
            last = r
        return {"text": "".join(text), "stop": last.finish_reason or "stop", "in": last.prompt_tokens,
                "out": last.generation_tokens, "tps": round(last.generation_tps, 1), "secs": round(time.time() - t0, 1),
                "seed": seed}


def adapter_info():
    a = json.loads((ROOT / "train/ADAPTER.json").read_text())
    if sha256_file(Path(a["path"]) / "adapters.safetensors") != a["sha256"]:
        raise SystemExit("adapter file changed")
    return a


def run_condition(which, arm, reps):
    frozen.check()
    check_model()
    ad = adapter_info() if arm == "D" else None
    runner = Runner(adapter=ad["path"] if ad else None)
    prompts = [json.loads(l) for l in open(ROOT / f"{which}/prompts.jsonl")]
    jobs = [(p, rep) for rep in range(1, reps + 1) for p in prompts]
    random.Random(seed_of(which, arm, "order")).shuffle(jobs)
    outdir = ROOT / "runs" / which / arm
    outdir.mkdir(parents=True, exist_ok=True)
    for p, rep in jobs:
        fp = outdir / f"{p['id']}__r{rep}.json"
        if fp.exists():
            continue
        g = runner.generate(messages(arm, p["prompt"]), seed_of(arm, p["id"], rep))
        rec = {"prompt_id": p["id"], "arm": arm, "rep": rep, "model": MODEL["repo"], "revision": MODEL["revision"],
               "adapter": ad and {"path": ad["path"], "sha256": ad["sha256"], "checkpoint": ad["checkpoint"]},
               "sampling": {"temp": TEMP, "top_p": TOP_P, "top_k": TOP_K, "max_tokens": MAX_TOKENS,
                            "enable_thinking": False},
               "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "calls": [g], "final_text": g["text"], "final_stop": g["stop"],
               "usd": 0.0, "secs": g["secs"], "revised": False}
        fp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(f"{which}/{arm}/{p['id']}/r{rep}", g["stop"], f"{g['out']} tok", f"{g['secs']}s", flush=True)


def train_requests():
    reqs = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "train/requests.jsonl")}
    p2 = json.loads((ROOT / "train/p2_ids.json").read_text())["ids"]
    return reqs, p2


def run_T(mode):
    frozen.check()
    check_model()
    tf = json.loads((ROOT / "TRAIN_FROZEN.json").read_text())
    bad = [f for f, h in tf["sha256"].items() if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h]
    if bad:
        raise SystemExit(f"training files changed since TRAIN_FROZEN.json: {bad}")
    import train_filter                          # only mode T opens the shared phrase list in keys/
    reqs, p2 = train_requests()
    ids = p2 if mode == "p2" else [i for i in reqs if i not in set(p2)]
    attempts = 1 if mode == "p2" else TARGET_ATTEMPTS
    outdir = ROOT / "train" / mode
    outdir.mkdir(parents=True, exist_ok=True)
    runner = Runner()
    for rid in ids:
        fp = outdir / f"{rid}.json"
        if fp.exists():
            continue
        req, tries = reqs[rid], []
        for k in range(attempts):
            g = runner.generate(messages("T", None, req), seed_of("T", rid, k))
            g["filter"] = train_filter.check(req, g["text"], g["stop"])
            tries.append(g)
            if not g["filter"]:
                break
        kept = next((t for t in tries if not t["filter"]), None)
        rec = {"id": rid, "family": req["family"], "mode": mode, "model": MODEL["repo"], "revision": MODEL["revision"],
               "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "tries": tries, "kept": kept is not None,
               "final_text": (kept or tries[0])["text"], "final_stop": (kept or tries[0])["stop"]}
        fp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(f"{mode}/{rid}", "kept" if kept else "rejected", f"after {len(tries)}",
              "" if kept else tries[-1]["filter"][:2], flush=True)


if __name__ == "__main__":
    a = sys.argv[1]
    if a in ("p2", "targets"):
        run_T(a)
    else:
        run_condition(a, sys.argv[2], int(sys.argv[3]))
