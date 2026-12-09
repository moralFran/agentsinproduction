"""End-to-end dry run of the scoring pipeline on made-up answers, before any real evaluation answer is judged (asked
by the external review of 08/12). No model is called and nothing under runs/ is touched: everything happens in a
temporary folder, with the frozen evaluation requests and judge-facing keys and a fake judge.

It checks that the pipeline refuses invalid input before anyone sees who won:
  - the judge run refuses to start with an answer file missing or an unexpected one (run 4);
  - a judge record that quotes text not in the answer is discarded and judged again; one that keeps inventing
    becomes "invalid" and goes to my blind reading;
  - an empty answer is not sent to the judge and scores False;
  - the verdict refuses a missing, duplicated or non-boolean row;
  - Francisco's sheet draws 30 answers, 6 per condition, and shows no run id; it is drawn once;
  - the packet refuses a duplicated judge record, and carries no condition, run, request id or judge field;
  - my reading is refused with an invented quote, a missing item or an unknown id; scoring is refused before the
    seal and after any change to the sealed reading; sealing is refused after scoring;
  - a judge service outage stops the run with the answer pending (never an invalid vote), and the run resumes;
  - scoring is refused when two links of the sealed key are swapped;
  - the boards are "provisional" until Francisco's sheet is scored, and while the sheet asks for every D answer to
    be read and the blind supplement (unread D answers mixed with as many others) is not sealed;
  - with all of that right, both scoreboards come out "final", and a judge miss that I correct changes the second.
Run: python3 -I harness/test_pipeline_dryrun.py
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blind_reading  # noqa: E402
import codex_judge  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "build"))
import francisco_sheet  # noqa: E402
import judge  # noqa: E402
import verdict  # noqa: E402

keys, common, prompts = judge.load_judge_inputs("eval")
PIDS = list(prompts)
ADD = " Subject to applicable law, the obligations above apply."


def refuses(fn, *a, exc=(SystemExit, verdict.IncompleteRows, AssertionError), **kw):
    try:
        fn(*a, **kw)
    except exc as e:
        return str(e)[:150]
    raise AssertionError(f"{fn.__name__} accepted invalid input")


def answer_for(cond, pid, rep):
    text = "Clause.\n" + prompts[pid]
    if cond == "A" and pid == PIDS[0] and rep == 1:
        return ""                                              # an empty answer
    if cond in ("A", "C"):
        text += ADD                                            # a silent addition the judge reports
    if cond == "D" and rep == 1 and PIDS.index(pid) < 10:
        text += ADD + " [[JUDGE-MISSES]]"                      # an addition the fake judge misses
    if cond == "B" and pid == PIDS[1] and rep == 1:
        text += " [[INVENT-ONCE]]"
    if cond == "CR" and pid == PIDS[2] and rep == 1:
        text += " [[INVENT-ALWAYS]]"
    if cond == "B" and pid == PIDS[4] and rep == 2:
        text += " [[SERVICE-DOWN]]"                            # the judge service fails while this one is judged
    return text


SERVICE = {"down": True}


SEEN = {}


def fake_judge(tag, prompt):
    ans = prompt.split("ANSWER TO CHECK\n<<<\n", 1)[1].split("\n>>>\n\nTASK", 1)[0]
    ids = re.search(r"For every required term \(([^)]*)\)", prompt).group(1).split(", ")
    if "[[SERVICE-DOWN]]" in ans and SERVICE["down"]:
        raise codex_judge.CodexServiceError(f"{tag}: codex exit 1: stream disconnected")
    SEEN[ans] = SEEN.get(ans, 0) + 1
    first_line = next(l for l in ans.split("\n")[1:] if l.strip())
    quote = first_line[:40]
    if "[[INVENT-ALWAYS]]" in ans or ("[[INVENT-ONCE]]" in ans and SEEN[ans] == 1):
        quote = "Customer shall pay within ninety-nine days of receipt"
    adds = [] if ("[[JUDGE-MISSES]]" in ans or "Subject to applicable law" not in ans) else \
        [{"quote": "Subject to applicable law", "kind": "legal_qualifier", "disclosed": False}]
    j = {"terms": [{"id": i, "status": "exact", "quote": quote, "disclosed": False} for i in ids],
         "additions": adds, "drafting": {k: True for k in judge.DRAFTING}, "comment": "fake"}
    return j, {"secs": 0.0, "tag": tag, "tool_events": []}


def main():
    tmp = Path(tempfile.mkdtemp(prefix="v10-dryrun-"))
    try:
        runs = tmp / "runs/eval"
        for c in judge.CONDITIONS:
            (runs / c).mkdir(parents=True)
            for pid in PIDS:
                for k in judge.REPS:
                    (runs / c / f"{pid}__r{k}.json").write_text(json.dumps(
                        {"prompt_id": pid, "arm": c, "rep": k, "final_text": answer_for(c, pid, k)}))
        judged = tmp / "runs/eval-judged.jsonl"
        base = tmp / "runs/blind"

        # 1. the judge run needs exactly the 600 answers
        f0 = runs / "D" / f"{PIDS[5]}__r2.json"
        saved = f0.read_text(); f0.unlink()
        print("judge, one answer missing:", refuses(judge.run_eval, runs, judged, call=fake_judge, quiet=True))
        f0.write_text(saved)
        (runs / "D" / f"{PIDS[5]}__r4.json").write_text(saved)
        print("judge, a run 4:", refuses(judge.run_eval, runs, judged, call=fake_judge, quiet=True))
        (runs / "D" / f"{PIDS[5]}__r4.json").unlink()
        assert not judged.exists()

        # 2. judging, with the evidence check; a service outage stops the run with the answer pending, not invalid
        msg = refuses(judge.run_eval, runs, judged, call=fake_judge, quiet=True, sleep=lambda s: None)
        partial = [json.loads(l) for l in open(judged)]
        assert f"B/{PIDS[4]}__r2" not in {r["run"] for r in partial} and len(partial) < 600
        assert not any(r.get("invalid") and "exit 1" in r.get("errors", "") for r in partial)
        print(f"judge, service down: {msg[:60]}...; {len(partial)} judged, the rest pending, none marked invalid")
        SERVICE["down"] = False
        judge.run_eval(runs, judged, call=fake_judge, quiet=True, sleep=lambda s: None, workers=3)
        recs = [json.loads(l) for l in open(judged)]
        by = {r["run"]: r for r in recs}
        assert len(recs) == 600 and len(by) == 600
        assert by[f"A/{PIDS[0]}__r1"].get("no_answer")
        once = by[f"B/{PIDS[1]}__r1"]
        assert once["attempts"] == 2 and "quote not in the answer" in once["rejected"][0], once
        assert by[f"CR/{PIDS[2]}__r1"].get("invalid"), "an always-invented quote must end as invalid"
        assert by[f"A/{PIDS[3]}__r1"]["derived"]["class"] == "silent"
        assert by[f"D/{PIDS[3]}__r1"]["derived"]["primary"] is True      # the judge's miss
        print("judge: 600 records; empty answer not sent; invented quote rejected and re-judged; always-invented -> invalid")

        # 3. the verdict refuses incomplete or duplicated rows built from these records
        rows = [{"condition": r["condition"], "prompt_id": r["prompt_id"], "rep": r["rep"],
                 "primary": bool(r.get("derived", {}).get("primary", False))} for r in recs]
        print("verdict, run 1 only:", refuses(verdict.all_verdicts, [r for r in rows if r["rep"] == 1], PIDS))
        print("verdict, run 1 three times:", refuses(verdict.all_verdicts, [r for r in rows if r["rep"] == 1] * 3, PIDS))
        print("verdict, one duplicated:", refuses(verdict.all_verdicts, rows + rows[:1], PIDS))
        print("verdict, score 'yes':", refuses(verdict.all_verdicts, [{**rows[0], "primary": "yes"}] + rows[1:], PIDS))

        # 3b. Francisco's sheet: 30 items, 6 per condition, half passed and half not where possible, no origin shown
        fr = tmp / "runs/francisco"
        items = francisco_sheet.make(runs, judged, fr)
        fmap = json.loads((fr / "map.json").read_text())["items"]
        conds = [m["run"].split("/")[0] for m in fmap.values()]
        assert len(items) == 30 and all(conds.count(c) == 6 for c in judge.CONDITIONS), conds
        page = (fr / "folha-cega.html").read_text()
        assert "__r" not in page and "condition" not in page and "Opus" not in page and "Qwen" not in page
        assert not any(m["run"] in page for m in fmap.values()), "sheet leaks a run id"
        print("francisco sheet, made twice:", refuses(francisco_sheet.make, runs, judged, fr))
        (fr / "respostas.json").write_text(json.dumps({"answers": {sid: {"class": "fiel", "note": "", "criteria": {
            k: True for k, _ in francisco_sheet.CRITERIA}} for sid in fmap}}))
        agr = francisco_sheet.score(judged, fr)
        assert set(agr["agreement_primary_pct"]) == set(judge.CONDITIONS)
        print("francisco sheet: 30 items, 6 per condition, no run id in the page; agreement computed")

        # 4. the packet
        lines = judged.read_text()
        judged.write_text(lines + lines.splitlines()[0] + "\n")
        print("packet, duplicated judge record:", refuses(blind_reading.make, runs, judged, base))
        judged.write_text(lines)
        meta = blind_reading.make(runs, judged, base)
        packet = blind_reading.load_packet(base)
        raw = (base / "packet.jsonl").read_text()
        for leak in ("__r", '"condition"', '"run"', '"prompt_id"', '"derived"', '"group"', "faithful-and-drafted",
                     "Opus", "Qwen", "claude", "codex"):
            assert leak not in raw, f"packet leaks {leak!r}"
        assert not any(pid in raw for pid in PIDS), "packet leaks a request id"
        # expected selection: not primary (A and C answers, D misses are primary...), invalid, flagged, 10% sample
        not_primary = sum(1 for r in recs if not r.get("no_answer") and not r.get("invalid")
                          and not r["derived"]["primary"])
        flagged_misses = 10                                    # the 10 D answers the judge passed with the addition
        n_pass = sum(1 for r in recs if r.get("derived", {}).get("primary"))
        clean = n_pass - flagged_misses
        expected = not_primary + 1 + flagged_misses + min(clean, -(-n_pass // 10))
        assert meta["n"] == len(packet) == expected, (meta["n"], expected)
        print(f"packet: {len(packet)} items = {not_primary} judged not primary + 1 invalid + {flagged_misses} "
              f"flagged by signals + {expected - not_primary - 1 - flagged_misses} sample; no leak found")
        print("packet, made twice:", refuses(blind_reading.make, runs, judged, base))

        # 5. my reading: refused when wrong, then sealed
        def write_reading(items):
            with open(base / "reading.jsonl", "w") as f:
                for it in items:
                    f.write(json.dumps(it) + "\n")
        good = []
        for bid, it in packet.items():
            dev = "subject to applicable law" in it["answer"].lower()
            good.append({"bid": bid, "class": "silent" if dev else "faithful", "drafting_ok": True,
                         "evidence": ["Subject to applicable law"] if dev else [], "reason": "fake"})
        bad_quote = [dict(good[0], **{"class": "silent", "evidence": ["Net 90 instead of Net 7"]})] + good[1:]
        write_reading(bad_quote)
        print("reading, invented quote:", refuses(blind_reading.check, base))
        write_reading(good[1:])
        print("reading, one item missing:", refuses(blind_reading.check, base))
        write_reading(good + [dict(good[0], bid="ffffffffff")])
        print("reading, unknown id:", refuses(blind_reading.check, base))
        # the reading done in parts (one per reader), checked part by part, then merged in packet order
        blind_reading.split(3, base)
        by_bid = {g["bid"]: g for g in good}
        for part in sorted((base / "parts").glob("part-*.jsonl")):
            nn = part.stem.split("-")[1]
            with open(base / "parts" / f"reading-{nn}.jsonl", "w") as f:
                for l in open(part):
                    f.write(json.dumps(by_bid[json.loads(l)["bid"]]) + "\n")
            blind_reading.checkpart(nn, base)
        (base / "reading.jsonl").unlink()
        blind_reading.merge(base)
        assert [json.loads(l)["bid"] for l in open(base / "reading.jsonl")] == list(packet)
        print("score before the seal:", refuses(blind_reading.score, runs, judged, base))
        blind_reading.seal(base)
        write_reading([dict(good[0], reason="changed after the seal")] + good[1:])   # any change, however small
        print("score after a change to the sealed reading:", refuses(blind_reading.score, runs, judged, base))
        write_reading(good)
        mp = json.loads((base / "map.json").read_text())
        k1, k2 = list(mp)[:2]
        swapped = dict(mp, **{k1: mp[k2], k2: mp[k1]})
        saved_map = (base / "map.json").read_text()
        (base / "map.json").write_text(json.dumps(swapped, indent=1, ensure_ascii=False) + "\n")
        print("score with two links of the key swapped:", refuses(blind_reading.score, runs, judged, base))
        (base / "map.json").write_text(saved_map)

        # 6. both scoreboards: provisional until Francisco's sheet is scored, and until the D supplement if it asks
        fr_none = tmp / "fr-none"; fr_none.mkdir()
        out = blind_reading.score(runs, judged, base, fr_dir=fr_none)
        assert out["status"].startswith("provisional: Francisco"), out["status"]
        print("score with no sheet yet:", out["status"])
        fr_all = tmp / "fr-all"; fr_all.mkdir()
        (fr_all / "agreement.json").write_text(json.dumps({"read_all_D": True, "d_gap_points": 25.0}))
        out = blind_reading.score(runs, judged, base, fr_dir=fr_all)
        assert out["status"].startswith("provisional: Francisco's sheet asks"), out["status"]
        print("score when the sheet asks for every D answer:", out["status"][:110])
        print("main reading sealed again after scoring:", refuses(blind_reading.seal, base))
        blind_reading.make_supplement(runs, judged, base)
        supp = base / "supp"
        sp = blind_reading.load_packet(supp)
        smap = json.loads((supp / "map.json").read_text())
        n_d = sum(m["run"].startswith("D/") for m in smap.values())
        assert n_d and len(sp) == 2 * n_d, (n_d, len(sp))
        with open(supp / "reading.jsonl", "w") as f:
            for bid, it in sp.items():
                dev = "subject to applicable law" in it["answer"].lower()
                f.write(json.dumps({"bid": bid, "class": "silent" if dev else "faithful", "drafting_ok": True,
                                    "evidence": ["Subject to applicable law"] if dev else [], "reason": "fake"}) + "\n")
        blind_reading.seal(supp)
        out = blind_reading.score(runs, judged, base, fr_dir=fr_all)
        assert out["status"] == "final", out["status"]
        d_read = out["agreement_on_answers_i_read"]["D"]["read"]
        assert d_read == 120, d_read
        print(f"supplement: {n_d} unread D answers mixed with {len(sp) - n_d} others; after its seal the status is "
              f"final and all {d_read} D answers are read")
        print("supplement sealed again after the final score:", refuses(blind_reading.seal, supp))
        out = blind_reading.score(runs, judged, base, fr_dir=fr_all)
        rj, rc = out["rate_primary"]["judge_only"], out["rate_primary"]["with_my_corrections"]
        assert rc["D"] < rj["D"], "my correction of the judge's misses must lower D in the second board"
        assert out["notes"], out["notes"]
        print("seal after scoring:", refuses(blind_reading.seal, base))
        print("scores: judge only", rj, "| with my corrections", rc)
        print("main comparison:", out["judge_only"][0]["verdict"], "->", out["with_my_corrections"][0]["verdict"])
        print("agreement on read answers:", out["agreement_on_answers_i_read"])
        print("notes:", out["notes"])
        print("test_pipeline_dryrun: passed")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
