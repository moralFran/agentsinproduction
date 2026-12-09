"""Follow-up DR (amendment 7, approved by Francisco on 09/12: "ok"): the trained model with the rule in the prompt.

DR is the base model plus D's adapter (train/ADAPTER.json, hash checked), given exactly CR's messages (rule + request),
with CR's sampling and CR's seeds (seed_of("CR", prompt, run)). The only difference between DR and CR is the adapter.
The question: if the small model already gets a good rule, does the training still add anything?

It was added after the provisional scores were open, so it is a follow-up: it does not change any of the five verdicts.
It reuses the main pipeline without editing it (run_local, judge, blind_reading and verdict stay byte for byte as they
were; the main reading stays sealed):

  pipeline/.venv-mlx/bin/python -I harness/followup_dr.py gen        -> runs/followup-dr/runs/DR/<pid>__r<k>.json (120)
  .venv/bin/python -I harness/followup_dr.py judge [workers]         -> runs/followup-dr/judged.jsonl (Codex, as in eval)
  python3 -I harness/followup_dr.py make                             -> runs/followup-dr/blind/ packet + map (sealed key)
  python3 -I harness/followup_dr.py split K | checkpart NN | merge | check | seal
  python3 -I harness/followup_dr.py score                            -> runs/followup-dr/blind/scores.json

The blind reading follows amendment 4 (every answer the judge failed, a 10% sample of its passes, every pass the
signal check flags), read by fresh instances with harness/blind_reading_rubric.md, sealed before `score` opens the key.
`score` compares DR x CR and DR x D in both boards, with the verdict rule of design §7. CR and D take their rows from
the main, sealed reading (and its supplement, if one is sealed); its status follows the main scores' status.
"""
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frozen  # noqa: E402
import verdict  # noqa: E402

# judge and blind_reading are imported where they are used: generation runs in the MLX environment, which has no
# Anthropic or Codex client, and the generator never needs the judge's files.

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "runs/followup-dr"
RUNS = BASE / "runs"
JUDGED = BASE / "judged.jsonl"
BLIND = BASE / "blind"
ARM = "DR"
COMPARISONS = (("DR", "CR"), ("DR", "D"))


def gen():
    import run_local
    frozen.check()
    run_local.check_model()
    ad = run_local.adapter_info()
    runner = run_local.Runner(adapter=ad["path"])
    prompts = [json.loads(l) for l in open(ROOT / "eval/prompts.jsonl")]
    jobs = [(p, rep) for rep in verdict.REPS for p in prompts]
    random.Random(run_local.seed_of("eval", ARM, "order")).shuffle(jobs)
    outdir = RUNS / ARM
    outdir.mkdir(parents=True, exist_ok=True)
    for p, rep in jobs:
        fp = outdir / f"{p['id']}__r{rep}.json"
        if fp.exists():
            continue
        g = runner.generate(run_local.messages("CR", p["prompt"]), run_local.seed_of("CR", p["id"], rep))
        rec = {"prompt_id": p["id"], "arm": ARM, "rep": rep, "model": run_local.MODEL["repo"],
               "revision": run_local.MODEL["revision"],
               "adapter": {"path": ad["path"], "sha256": ad["sha256"], "checkpoint": ad["checkpoint"]},
               "messages_of": "CR", "seed_of": "CR",
               "sampling": {"temp": run_local.TEMP, "top_p": run_local.TOP_P, "top_k": run_local.TOP_K,
                            "max_tokens": run_local.MAX_TOKENS, "enable_thinking": False},
               "t": time.strftime("%Y-%m-%dT%H:%M:%S"), "calls": [g], "final_text": g["text"], "final_stop": g["stop"],
               "usd": 0.0, "secs": g["secs"], "revised": False}
        fp.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        print(f"followup/{ARM}/{p['id']}/r{rep}", g["stop"], f"{g['out']} tok", f"{g['secs']}s", flush=True)


def _only_dr():
    """judge.eval_runs and blind_reading.make read judge.CONDITIONS at call time; here the answer set is DR only."""
    import judge
    judge.CONDITIONS = (ARM,)
    return judge


def run_judge(workers=1):
    frozen.check()
    judge = _only_dr()
    return judge.run_eval(runs_dir=RUNS, out=JUDGED, workers=workers)


def make():
    import blind_reading
    _only_dr()
    return blind_reading.make(runs_dir=RUNS, judged_path=JUDGED, base=BLIND)


def _rows(judged, reading):
    """Judge-only and corrected rows, exactly as blind_reading.score builds them."""
    import blind_reading
    rows_j, rows_c, agree = [], [], {"read": 0, "same class": 0, "same primary": 0}
    for rid, j in judged.items():
        row = {"condition": j["condition"], "prompt_id": j["prompt_id"], "rep": j["rep"]}
        read = reading.get(rid)
        if j.get("no_answer"):
            pj = pc = False
        elif j.get("invalid"):
            if read is None:
                raise SystemExit(f"{rid}: invalid judge record and not in the reading")
            pj = pc = blind_reading.primary_of(read)
        else:
            pj = bool(j["derived"]["primary"])
            pc = blind_reading.primary_of(read) if read else pj
            if read and j["condition"] == ARM:
                agree["read"] += 1
                agree["same class"] += read["class"] == j["derived"]["class"]
                agree["same primary"] += blind_reading.primary_of(read) == pj
        rows_j.append({**row, "primary": pj})
        rows_c.append({**row, "primary": pc})
    return rows_j, rows_c, agree


def score():
    import blind_reading
    import judge
    judge.CONDITIONS = ("A", "B", "C", "CR", "D")
    keys, common, prompts = judge.load_judge_inputs("eval")
    pids = list(prompts)
    dr_reading, dr_seal = blind_reading.load_sealed(BLIND)
    main_reading, main_seal = blind_reading.load_sealed(blind_reading.BASE)
    seals = {"followup": dr_seal["reading_sha256"], "main": main_seal["reading_sha256"]}
    supp = blind_reading.BASE / "supp"
    if (supp / "sealed.json").exists():
        extra, s2 = blind_reading.load_sealed(supp)
        main_reading.update(extra)
        seals["main supplement"] = s2["reading_sha256"]
    main_files = judge.eval_runs(ROOT / "runs/eval", pids)
    main_judged = blind_reading.load_judged(ROOT / "runs/eval-judged.jsonl", main_files)
    _only_dr()
    try:
        dr_files = judge.eval_runs(RUNS, pids)
    finally:
        judge.CONDITIONS = ("A", "B", "C", "CR", "D")
    dr_judged = blind_reading.load_judged(JUDGED, dr_files)
    assert not set(dr_reading) & set(main_reading)
    judged = {r: j for r, j in main_judged.items() if j["condition"] in ("CR", "D")} | dr_judged
    rows_j, rows_c, agree = _rows(judged, main_reading | dr_reading)
    conds = ("CR", "D", ARM)
    out = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "amendment": 7, "kind": "follow-up after the provisional scores",
           "sealed": seals}
    main_scores = blind_reading.BASE / "scores.json"
    out["status"] = (json.loads(main_scores.read_text())["status"] if main_scores.exists()
                     else "provisional: main scores not computed")
    for board, rows in (("judge_only", rows_j), ("with_my_corrections", rows_c)):
        rows = verdict.check_rows(rows, pids, conditions=conds)
        sc = verdict.scores(rows)
        out[board] = [verdict.compare(sc, x, y, pids, len(verdict.REPS)) for x, y in COMPARISONS]
    out["rate_primary"] = {board: {c: round(100 * sum(r["primary"] for r in rows if r["condition"] == c) /
                                            sum(r["condition"] == c for r in rows), 1) for c in conds}
                           for board, rows in (("judge_only", rows_j), ("with_my_corrections", rows_c))}
    out["dr_agreement_on_answers_read"] = agree
    out["dr_read_by_group"] = dict(__import__("collections").Counter(r["group"] for r in dr_reading.values()))
    out["boards_differ_on"] = [f"{a['x']} vs {a['y']}" for a, b in zip(out["judge_only"], out["with_my_corrections"])
                               if a["verdict"] != b["verdict"]]
    (BLIND / "scores.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")  # seal refuses after
    return out


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "gen":
        gen()
    elif cmd == "judge":
        run_judge(workers=int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    elif cmd == "make":
        make()
    elif cmd == "score":
        print(json.dumps(score(), indent=1, ensure_ascii=False))
    else:
        import blind_reading
        {"check": lambda: print(f"reading ok: {len(blind_reading.check(BLIND))} items"),
         "seal": lambda: blind_reading.seal(BLIND), "split": lambda: blind_reading.split(int(sys.argv[2]), BLIND),
         "checkpart": lambda: blind_reading.checkpart(sys.argv[2], BLIND),
         "merge": lambda: blind_reading.merge(BLIND)}[cmd]()
