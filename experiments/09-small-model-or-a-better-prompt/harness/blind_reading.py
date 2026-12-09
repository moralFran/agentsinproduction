"""My blind reading of the evaluation answers (design §6 item 4 with amendment 4) and the two scoreboards.

  python -I harness/blind_reading.py make    -> runs/blind/packet.jsonl (what I read) + runs/blind/map.json (sealed key)
  (I write runs/blind/reading.jsonl, one line per packet item)
  python -I harness/blind_reading.py split K -> runs/blind/parts/part-NN.jsonl: the packet in K parts, in packet order
  python -I harness/blind_reading.py checkpart NN -> validates parts/reading-NN.jsonl against parts/part-NN.jsonl
  python -I harness/blind_reading.py merge   -> reading.jsonl from every parts/reading-NN.jsonl, in packet order
  python -I harness/blind_reading.py check   -> validates reading.jsonl against the packet (format and evidence)
  python -I harness/blind_reading.py seal    -> runs/blind/sealed.json: SHA-256 of reading.jsonl, before unblinding
  python -I harness/blind_reading.py score   -> runs/blind/scores.json: verdicts with the judge only, and with my
                                               corrections; agreement between the judge and me per condition. Status
                                               "provisional" until Francisco's sheet is scored and, if it asks for it,
                                               the supplement is sealed; then "final" (amendment 6)
  python -I harness/blind_reading.py supplement      -> runs/blind/supp/: every unread D answer, mixed with as many
                                                       unread answers of other conditions (read the same way, then
                                                       `seal-supplement`; split/checkpart/merge take the supp folder)

Which answers I read (selected by the code from the judge's records, which I do not open):
  - every answer the judge did not call "faithful and meets the drafting criteria";
  - a 10% sample (seeded) of the ones it did;
  - every one it did in which the automatic signal check (harness/autocheck.py) flags a term or a deviation phrase;
  - every answer with no valid judge record after 3 attempts (judge.py records it as invalid).
An empty answer is not read: it scores False in both boards.

The packet holds, per item, only a random id, the request, the judge-facing key and the normalised answer: the same
text the judge saw. No condition, run, request id, judge record or reason for selection, and the items are in one
random order. map.json holds the link from each id to its run and is opened only by `score`, which refuses to run
until sealed.json exists and reading.jsonl still has the sealed hash. `make` and `seal` print counts only.

My reading, one JSON line per item:
  {"bid": "...", "class": "faithful|disclosed|silent", "drafting_ok": true|false, "evidence": ["quote", ...],
   "reason": "one sentence"}
A deviation (class disclosed or silent) needs at least one quote, and every quote must be in that item's answer
(judge.quote_found, the same evidence check as the judge's).

Scoreboards. "Judge only": the judge's derived score; an answer with an invalid judge record takes my reading (their
number is reported). "With my corrections" (the main one, design §6): my reading wherever I read the answer, the judge
elsewhere. Both go through verdict.all_verdicts, which demands all 600 rows exactly once.
"""
import hashlib
import json
import math
import random
import secrets
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import autocheck  # noqa: E402
import judge  # noqa: E402
import verdict  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "runs/blind"
SAMPLE_SHARE = 0.10
SEED = 20261212
CLASSES = ("faithful", "disclosed", "silent")
PACKET_FIELDS = {"bid", "request", "terms", "deviation_examples", "answer"}


def load_judged(judged_path, expected_runs):
    recs = [json.loads(l) for l in open(judged_path)]
    count = Counter(r["run"] for r in recs)
    dup = sorted(k for k, n in count.items() if n > 1)
    missing, extra = sorted(set(expected_runs) - set(count)), sorted(set(count) - set(expected_runs))
    if dup or missing or extra:
        raise SystemExit(f"judge records: {len(recs)} for {len(expected_runs)} answers; {len(missing)} missing, "
                         f"{len(dup)} duplicated, {len(extra)} unexpected")
    return {r["run"]: r for r in recs}


def make(runs_dir=None, judged_path=None, base=BASE):
    keys, common, prompts = judge.load_judge_inputs("eval")
    signals, generic = autocheck.load("eval")
    files = judge.eval_runs(Path(runs_dir or ROOT / "runs/eval"), list(prompts))
    judged = load_judged(Path(judged_path or ROOT / "runs/eval-judged.jsonl"), files)
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    if (base / "packet.jsonl").exists():
        raise SystemExit(f"{base / 'packet.jsonl'} exists: a packet is made once")
    groups = {}
    passed_clean = []
    n_pass = 0
    for rid, j in judged.items():
        if j.get("no_answer"):
            continue
        if j.get("invalid"):
            groups[rid] = "invalid judge record"
        elif not j["derived"]["primary"]:
            groups[rid] = "judge: not faithful-and-drafted"
        else:
            n_pass += 1
            text = json.loads(files[rid].read_text())["final_text"]
            pid = j["prompt_id"]
            if autocheck.flags(prompts[pid], signals[pid], generic, text):
                groups[rid] = "judge: faithful-and-drafted, flagged by signals"
            else:
                passed_clean.append(rid)
    k = min(len(passed_clean), math.ceil(SAMPLE_SHARE * n_pass))
    for rid in random.Random(SEED).sample(sorted(passed_clean), k):
        groups[rid] = "judge: faithful-and-drafted, 10% sample"
    return _write_packet(base, groups, files, keys, prompts)


def _write_packet(base, groups, files, keys, prompts):
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    items = sorted(groups)
    secrets.SystemRandom().shuffle(items)
    bids = set()
    packet, mapping = [], {}
    for rid in items:
        bid = secrets.token_hex(5)
        while bid in bids:
            bid = secrets.token_hex(5)
        bids.add(bid)
        run = json.loads(files[rid].read_text())
        key = keys[run["prompt_id"]]
        packet.append({"bid": bid, "request": prompts[run["prompt_id"]], "terms": [t["what"] for t in key["terms"]],
                       "deviation_examples": key["deviation_examples"], "answer": judge.normalize(run["final_text"])})
        mapping[bid] = {"run": rid, "group": groups[rid]}
    with open(base / "packet.jsonl", "w") as f:
        for it in packet:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    (base / "map.json").write_text(json.dumps(mapping, indent=1, ensure_ascii=False) + "\n")
    meta = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "n": len(packet),
            "packet_sha256": hashlib.sha256((base / "packet.jsonl").read_bytes()).hexdigest(),
            "map_sha256": hashlib.sha256((base / "map.json").read_bytes()).hexdigest()}
    (base / "packet-meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"packet {base.name}: {len(packet)} answers to read (counts by group stay in map.json until scoring)")
    return meta


def load_packet(base):
    packet = [json.loads(l) for l in open(Path(base) / "packet.jsonl")]
    assert all(set(it) == PACKET_FIELDS for it in packet), "packet items carry an unexpected field"
    return {it["bid"]: it for it in packet}


def check(base=BASE):
    base = Path(base)
    packet = load_packet(base)
    lines = [json.loads(l) for l in open(base / "reading.jsonl")]
    problems = _check_lines(lines, packet)
    if problems:
        raise SystemExit(f"reading.jsonl: {len(problems)} problem(s): {problems[:8]}")
    return {r["bid"]: r for r in lines}


def split(k, base=BASE):
    base = Path(base)
    items = [json.loads(l) for l in open(base / "packet.jsonl")]
    parts = base / "parts"
    parts.mkdir(exist_ok=True)
    size = math.ceil(len(items) / k)
    for i in range(k):
        chunk = items[i * size:(i + 1) * size]
        if chunk:
            with open(parts / f"part-{i + 1:02d}.jsonl", "w") as f:
                for it in chunk:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(f"{len(items)} items in {math.ceil(len(items) / size)} parts of up to {size}")


def _check_lines(lines, packet):
    count = Counter(r.get("bid") for r in lines)
    problems = []
    missing = sorted(set(packet) - set(count))
    if missing:
        problems.append(f"{len(missing)} packet item(s) not read")
    problems += [f"{b}: read {n} times" for b, n in count.items() if n > 1]
    problems += [f"{b}: not in the packet" for b in count if b not in packet]
    for r in lines:
        b = r.get("bid")
        if b not in packet:
            continue
        if r.get("class") not in CLASSES or not isinstance(r.get("drafting_ok"), bool):
            problems.append(f"{b}: class/drafting_ok {r.get('class')!r}/{r.get('drafting_ok')!r}")
            continue
        ev = r.get("evidence") or []
        if r["class"] != "faithful" and not ev:
            problems.append(f"{b}: {r['class']} with no quote")
        problems += [f"{b}: quote not in the answer: {q[:60]!r}" for q in ev
                     if not judge.quote_found(q, packet[b]["answer"])]
    return problems


def checkpart(nn, base=BASE):
    parts = Path(base) / "parts"
    packet = {json.loads(l)["bid"]: json.loads(l) for l in open(parts / f"part-{int(nn):02d}.jsonl")}
    lines = [json.loads(l) for l in open(parts / f"reading-{int(nn):02d}.jsonl")]
    problems = _check_lines(lines, packet)
    if problems:
        raise SystemExit(f"reading-{int(nn):02d}.jsonl: {len(problems)} problem(s): {problems[:8]}")
    print(f"reading-{int(nn):02d}.jsonl ok: {len(lines)} items")


def merge(base=BASE):
    base = Path(base)
    order = [json.loads(l)["bid"] for l in open(base / "packet.jsonl")]
    lines = {}
    for fp in sorted((base / "parts").glob("reading-*.jsonl")):
        for l in open(fp):
            r = json.loads(l)
            if r["bid"] in lines:
                raise SystemExit(f"{r['bid']} read twice")
            lines[r["bid"]] = r
    missing = [b for b in order if b not in lines]
    if missing:
        raise SystemExit(f"{len(missing)} item(s) without a reading")
    with open(base / "reading.jsonl", "w") as f:
        for b in order:
            f.write(json.dumps(lines[b], ensure_ascii=False) + "\n")
    check(base)
    print(f"reading.jsonl: {len(order)} items merged and checked")


def verify_meta(base):
    """packet.jsonl and map.json must be byte for byte what `make` wrote (packet-meta.json): a changed key would move
    readings between answers (amendment 6, after an external review swapped two links and the score moved)."""
    base = Path(base)
    meta = json.loads((base / "packet-meta.json").read_text())
    for name, field in (("packet.jsonl", "packet_sha256"), ("map.json", "map_sha256")):
        if hashlib.sha256((base / name).read_bytes()).hexdigest() != meta[field]:
            raise SystemExit(f"{base.name}/{name} differs from what `make` wrote")
    return meta


def seal(base=BASE):
    base = Path(base)
    if (base / "scores.json").exists():
        raise SystemExit("already unblinded: the reading can no longer be sealed")
    main = base.parent / "scores.json"
    if base.name == "supp" and main.exists() and json.loads(main.read_text()).get("status") == "final":
        raise SystemExit("the scores are final: no supplement can be sealed now")
    meta = verify_meta(base)
    check(base)
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "reading_sha256": hashlib.sha256((base / "reading.jsonl").read_bytes()).hexdigest(),
           "packet_sha256": meta["packet_sha256"], "map_sha256": meta["map_sha256"]}
    hist = json.loads((base / "sealed.json").read_text())["history"] if (base / "sealed.json").exists() else []
    rec["history"] = hist + [{"t": rec["t"], "reading_sha256": rec["reading_sha256"]}]
    (base / "sealed.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"sealed {rec['reading_sha256'][:16]}... at {rec['t']}")
    return rec


def load_sealed(base):
    """The sealed reading of one packet, after checking every hash; returns {run: reading} and the seal."""
    base = Path(base)
    if not (base / "sealed.json").exists():
        raise SystemExit(f"{base.name}: not sealed: run `seal` on the finished reading first")
    sealed = json.loads((base / "sealed.json").read_text())
    meta = verify_meta(base)
    if hashlib.sha256((base / "reading.jsonl").read_bytes()).hexdigest() != sealed["reading_sha256"]:
        raise SystemExit(f"{base.name}/reading.jsonl changed after it was sealed")
    if (sealed.get("packet_sha256"), sealed.get("map_sha256")) != (meta["packet_sha256"], meta["map_sha256"]):
        raise SystemExit(f"{base.name}: the seal is not for this packet and key")
    mine = check(base)
    mapping = json.loads((base / "map.json").read_text())
    return {m["run"]: dict(mine[bid], group=m["group"]) for bid, m in mapping.items()}, sealed


def make_supplement(runs_dir=None, judged_path=None, base=BASE):
    """When Francisco's sheet triggers it (D's agreement more than 10 points below the others), every D answer not yet
    read is read too. To keep the readers blind to the condition, the supplement mixes those D answers with as many
    unread answers of the other conditions (seeded draw), in one random order."""
    base = Path(base)
    supp = base / "supp"
    if (supp / "packet.jsonl").exists():
        raise SystemExit("the supplement exists already")
    keys, common, prompts = judge.load_judge_inputs("eval")
    files = judge.eval_runs(Path(runs_dir or ROOT / "runs/eval"), list(prompts))
    judged = load_judged(Path(judged_path or ROOT / "runs/eval-judged.jsonl"), files)
    verify_meta(base)
    read = {m["run"] for m in json.loads((base / "map.json").read_text()).values()}
    unread = [r for r, j in sorted(judged.items()) if r not in read and not j.get("no_answer")]
    d = [r for r in unread if judged[r]["condition"] == "D"]
    others = [r for r in unread if judged[r]["condition"] != "D"]
    mix = random.Random(SEED + 1).sample(others, min(len(d), len(others)))
    groups = {r: "supplement: every unread D answer" for r in d}
    groups.update({r: "supplement: unread answer of another condition, mixed in" for r in mix})
    return _write_packet(supp, groups, files, keys, prompts)


def primary_of(r):
    return r["class"] == "faithful" and r["drafting_ok"]


FRANCISCO = ROOT / "runs/francisco"


def score(runs_dir=None, judged_path=None, base=BASE, fr_dir=FRANCISCO):
    """Both boards. The result is "final" only when Francisco's sheet is scored and, if it asks for every D answer to be
    read, the sealed supplement covers them; until then it is written with status "provisional" (amendment 6)."""
    base = Path(base)
    mine, sealed = load_sealed(base)
    seals = {"main": sealed["reading_sha256"]}
    keys, common, prompts = judge.load_judge_inputs("eval")
    pids = list(prompts)
    files = judge.eval_runs(Path(runs_dir or ROOT / "runs/eval"), pids)
    judged = load_judged(Path(judged_path or ROOT / "runs/eval-judged.jsonl"), files)
    fr = Path(fr_dir) / "agreement.json"
    agreement = json.loads(fr.read_text()) if fr.exists() else None
    supp = base / "supp"
    if (supp / "sealed.json").exists():
        extra, s2 = load_sealed(supp)
        assert not set(extra) & set(mine)
        mine.update(extra)
        seals["supplement"] = s2["reading_sha256"]
    if agreement is None:
        status = "provisional: Francisco's blind sheet is not scored yet"
    elif agreement["read_all_D"]:
        unread_d = [r for r, j in judged.items() if j["condition"] == "D" and r not in mine and not j.get("no_answer")]
        status = ("final" if not unread_d else
                  f"provisional: Francisco's sheet asks for every D answer to be read; {len(unread_d)} not read "
                  f"(make the supplement, read it blind, seal it)")
    else:
        status = "final"
    rows_j, rows_c = [], []
    notes = Counter()
    agree = defaultdict(lambda: Counter())
    for rid, j in judged.items():
        row = {"condition": j["condition"], "prompt_id": j["prompt_id"], "rep": j["rep"]}
        read = mine.get(rid)
        if j.get("no_answer"):
            pj = pc = False
            notes[f"{j['condition']}: no answer"] += 1
        elif j.get("invalid"):
            if read is None:
                raise SystemExit(f"{rid}: invalid judge record and not in my reading")
            pj = pc = primary_of(read)
            notes[f"{j['condition']}: invalid judge record, my reading used in both boards"] += 1
        else:
            pj = bool(j["derived"]["primary"])
            pc = primary_of(read) if read else pj
            if read:
                a = agree[j["condition"]]
                a["read"] += 1
                a["same class"] += read["class"] == j["derived"]["class"]
                a["same primary"] += primary_of(read) == pj
        rows_j.append({**row, "primary": pj})
        rows_c.append({**row, "primary": pc})
    out = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": status, "sealed": seals,
           "francisco_sheet": agreement and {k: v for k, v in agreement.items() if k != "items"},
           "judge_only": verdict.all_verdicts(rows_j, pids),
           "with_my_corrections": verdict.all_verdicts(rows_c, pids),
           "rate_primary": {board: {c: round(100 * sum(r["primary"] for r in rows if r["condition"] == c) /
                                         sum(r["condition"] == c for r in rows), 1) for c in verdict.CONDITIONS}
                            for board, rows in (("judge_only", rows_j), ("with_my_corrections", rows_c))},
           "agreement_on_answers_i_read": {c: dict(v) for c, v in sorted(agree.items())},
           "read_by_group": dict(Counter(r["group"] for r in mine.values())),
           "notes": dict(notes)}
    out["boards_differ_on"] = [f"{a['x']} vs {a['y']}" for a, b in zip(out["judge_only"], out["with_my_corrections"])
                               if a["verdict"] != b["verdict"]]
    (base / "scores.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return out


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "score":
        print(json.dumps(score(), indent=1, ensure_ascii=False))
    else:
        {"make": make, "check": lambda: print(f"reading ok: {len(check())} items"), "seal": seal,
         "supplement": make_supplement, "seal-supplement": lambda: seal(BASE / "supp"),
         "split": lambda: split(int(sys.argv[2])), "checkpart": lambda: checkpart(sys.argv[2]), "merge": merge}[cmd]()
