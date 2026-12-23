#!/usr/bin/env python3
"""Totals of a forced-answer replay file, and of its order check when FILE.order.jsonl exists.
  ../.venv/bin/python replay_summary.py FILE.jsonl
quality counts passes among the complete answers, operational among all; an answer cut at the output limit or empty is
not complete and never passes.
  ../.venv/bin/python replay_summary.py expect FILE.jsonl QUESTIONS        exit 1 unless so many questions are finished
  ../.venv/bin/python replay_summary.py expect FILE.cut.jsonl PAIRS ORDERS exit 1 unless so many pairs and order checks are there,
                                             all of them made from the histories (FILE.traces.jsonl) and settings of FILE.jsonl
With no file it checks itself on made-up rows."""
import hashlib, json, statistics, sys
from pathlib import Path

POLICIES = ("kept", "dropped")
CUT_STEPS = 2  # where the cut mode of forced_answer_replay.py ends a history


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def history_sha(history):
    return sha(json.dumps(history, sort_keys=True))


def history_key(r):
    """What a row was made from: model, question, history and settings."""
    return (r["model"], r["chunk"], r.get("history_sha256"), json.dumps(r.get("settings"), sort_keys=True))


def cut_history(trace):
    """The history a loop with a step limit of CUT_STEPS would hold when it stops; None when it would have answered."""
    turns = [i for i, m in enumerate(trace) if m["role"] == "assistant"]
    return trace[:turns[CUT_STEPS]] if len(turns) > CUT_STEPS else None


def eligible(rows, histories, model):
    """The saved histories the order check may use: for each question whose finished row reached the limit, the
    one history that row was made from. A history left by an attempt that failed afterwards is not used.
    Returns (histories, {chunk: why it was left out})."""
    finished = {r["chunk"]: r for r in rows if r["model"] == model and r["pass_kept"] is not None}
    by_chunk = {}
    for h in histories:
        if h["model"] == model:
            by_chunk.setdefault(h["chunk"], []).append(h)
    use, left_out = [], {}
    for chunk, saved in by_chunk.items():
        row = finished.get(chunk)
        if row is None or not row["reached_limit"]:
            left_out[chunk] = "its finished row did not reach the limit" if row else "it has no finished row"
            continue
        if "history_sha256" in row:
            fits = [h for h in saved if history_sha(h["history"]) == row["history_sha256"]]
        else:  # a row written before the hash existed: the only saved history, if its counts are the row's
            count = lambda h, role: sum(m["role"] == role for m in h["history"])
            fits = [h for h in saved if len(saved) == 1 and count(h, "tool") == row["calls"] and count(h, "assistant") == row.get("turns", count(h, "assistant"))]
        if len(fits) != 1:
            left_out[chunk] = f"{len(saved)} saved, {len(fits)} belong to its finished row"
            continue
        use.append(fits[0])
    return use, left_out


def same(a, b):
    """Whether two stored answers are the same text. None when only cut copies are stored (rows before 2026-12-22)."""
    if "answer_sha256" in a and "answer_sha256" in b:
        return a["answer_sha256"] == b["answer_sha256"]
    return None if max(len(a["answer"]), len(b["answer"])) >= 400 else a["answer"] == b["answer"]


def complete(answer):
    """Text that the model ended itself. Rows before 2026-12-22 may lack the reason and count as ended."""
    return not answer.get("no_answer") and answer.get("done_reason") in (None, "stop")


def rates(answers):
    """Quality: passes among the complete answers. Operational: passes among all of them."""
    whole = [a for a in answers if complete(a)]
    passed = sum(a["pass"] for a in whole)
    return {"complete": len(whole), "cut": sum(a.get("done_reason") == "length" for a in answers),
            "quality": f"{passed}/{len(whole)}", "operational": f"{passed}/{len(answers)}"}


def shortfall(rows, wanted):
    """What is missing from a file that should hold so many finished questions; None when complete."""
    good = [r for r in rows if r["pass_kept"] is not None]
    if len({r["chunk"] for r in good}) < wanted:
        return f"{len({r['chunk'] for r in good})} finished, expected {wanted}"
    if len({(r["model"], json.dumps(r.get("settings"), sort_keys=True)) for r in good}) != 1:
        return "rows of more than one model or group of settings"
    twice = len(good) - len({r["chunk"] for r in good})
    return f"{twice} questions finished more than once" if twice else None


def cut_shortfall(rows, traces, cuts, order_rows, wanted, orders):
    """What is wrong with the cut histories and order checks of a run; None when there are enough and all are the run's
    own: each cut is worked out again from the history its question's finished row was made from."""
    finished = {(r["model"], r["chunk"], r["trace_sha256"]): r for r in rows if r["pass_kept"] is not None and "trace_sha256" in r}
    own = set()
    for t in traces:
        row, history = finished.get((t["model"], t["chunk"], history_sha(t["history"]))), cut_history(t["history"])
        if row and history:
            own.add(history_key({**row, "history_sha256": history_sha(history), "settings": {**row["settings"], "steps": CUT_STEPS}}))
    if len({(m, c) for m, c, _ in finished}) != len(finished):
        return "a question of the run finished more than once"
    made = [history_key(r) for r in cuts]
    strange, strange_orders = sum(k not in own for k in made), sum(history_key(r) not in made for r in order_rows)
    if strange or len(set(made)) != len(made):
        return f"{strange} cut rows are not from this run's histories and settings, {len(made) - len(set(made))} are repeated"
    if strange_orders:
        return f"{strange_orders} order rows do not belong to a cut row"
    if len(made) < wanted:
        return f"{len(made)} finished, expected {wanted}"
    pairs = len({pair[0]["chunk"] for pair in order_pairs(order_rows)})
    return f"{pairs} order checks, expected {orders}" if pairs < orders else None


def totals(calls):
    """Sums over the final calls of one policy."""
    return {"calls": len(calls), "prompt_tokens": sum(c["prompt_tokens"] for c in calls), "read_tokens": sum(c["read_tokens"] for c in calls),
            "full_rereads": sum(c["read_tokens"] >= c["prompt_tokens"] for c in calls), "read_s": round(sum(c["read_s"] for c in calls), 1),
            "median_read_s": statistics.median(c["read_s"] for c in calls) if calls else None,
            "empty": sum(c["no_answer"] for c in calls), "asked_tools": sum(c["tool_calls_returned"] > 0 for c in calls),
            "passes": sum(c["pass"] for c in calls), "restored_from_cache": sum(c.get("restored", False) for c in calls),
            "cut_at_output_limit": sum(c.get("done_reason") == "length" for c in calls)}


def summary(rows):
    good = [r for r in rows if r["pass_kept"] is not None]
    limit = [r for r in good if r["reached_limit"]]
    out = {"questions": len(rows), "errors": len(rows) - len(good), "reached_limit": len(limit),
           # more than one of either means the file mixes runs: its totals are then not one measurement
           "models_and_settings": len({(r["model"], json.dumps(r.get("settings"), sort_keys=True)) for r in good}),
           "questions_finished_twice": len(good) - len({(r["model"], r["chunk"]) for r in good}),
           "own_passes": sum(r["own"]["pass"] for r in good if not r["reached_limit"]), "loop_secs": sum(r["loop_secs"] for r in good)}
    asked = [c for r in good for c in r.get("api_calls", []) if c["tool_calls"]]  # rows before 2026-12-23 have none
    out["replies_with_a_tool_call"] = len(asked)
    out["of_those_with_the_field"] = sum(c.get("thinking_present", c["thinking_chars"] > 0) for c in asked)
    out["of_those_with_reasoning"] = sum(c["thinking_chars"] > 0 for c in asked)
    for name in POLICIES:
        out[name] = {**totals([r[name] for r in limit]), "limit": rates([r[name] for r in limit]),
                     "all": rates([r[name] if r["reached_limit"] else r["own"] for r in good])}
        out[name]["score"] = sum(r["pass_" + name] for r in good)
        # one policy alone: the shared loop once and its own final calls. Rows before 2026-12-23 (no "complete") timed
        # the half second that each call waits for the log too
        out[name]["est_secs"] = round(out["loop_secs"] + sum(r[name]["secs"] - (0 if "complete" in r[name] else 0.5) for r in limit))
    return out


def order_pairs(rows):
    """The valid pairs of an order check: two rows of one model, one history (by its hash) and one group of
    settings, one with each policy first. Rows without a history hash, a repeated order and rows that differ in
    model, history or settings make no pair."""
    groups = {}
    for r in rows:
        if r.get("history_sha256"):
            groups.setdefault(history_key(r), []).append(r)
    return [v for v in groups.values() if sorted(r["first"] for r in v) == ["dropped", "kept"]]


def order_summary(all_rows):
    """The same final call when it runs first and when it runs second, over the valid pairs only."""
    pairs = order_pairs(all_rows)
    rows = [r for pair in pairs for r in pair]
    out = {"rows": len(all_rows), "pairs": len(pairs), "rows_outside_a_pair": len(all_rows) - len(rows)}
    for name in POLICIES:
        for place, picked in (("first", [r for r in rows if r["first"] == name]), ("second", [r for r in rows if r["first"] != name])):
            out[f"{name}_{place}"] = totals([r[name] for r in picked])
        out[f"{name}_warm_read"] = sum(r[name]["warm_read"] for r in rows)
        out[f"{name}_warm_restored"] = sum(r[name].get("warm_restored", False) for r in rows)
    for name in POLICIES:
        seen = [same(a[name], b[name]) for a, b in pairs]
        out[f"{name}_answer_both_orders"] = {"same": seen.count(True), "different": seen.count(False), "not_comparable": seen.count(None)}
        out[f"{name}_pass_differs"] = sum(a[name]["pass"] != b[name]["pass"] for a, b in pairs)
    return out


def selfcheck():
    call = lambda prompt, read, ok: {"prompt_tokens": prompt, "read_tokens": read, "read_s": read / 500, "secs": read / 500 + 2.5, "no_answer": False,
                                     "tool_calls_returned": 0, "pass": ok, "answer": "a", "warm_read": 1}
    rows = [{"model": "m", "chunk": 1, "pass_kept": True, "pass_dropped": True, "reached_limit": False, "loop_secs": 10, "own": {"pass": True}},
            {"model": "m", "chunk": 2, "pass_kept": True, "pass_dropped": False, "reached_limit": True, "loop_secs": 30, "kept": call(1000, 100, True), "dropped": call(900, 900, False)},
            {"model": "m", "chunk": 3, "pass_kept": None, "pass_dropped": None, "error": "x"}]
    s = summary(rows)
    assert (s["questions"], s["errors"], s["reached_limit"], s["own_passes"], s["loop_secs"]) == (3, 1, 1, 1, 40), s
    assert (s["models_and_settings"], s["questions_finished_twice"]) == (1, 0), s
    calls = [{"tool_calls": 1, "thinking_chars": 9}, {"tool_calls": 2, "thinking_chars": 0}, {"tool_calls": 0, "thinking_chars": 5}]
    calls[1]["thinking_present"] = True  # the field was there, and empty
    seen = summary([{**rows[0], "api_calls": calls}])
    assert (seen["replies_with_a_tool_call"], seen["of_those_with_the_field"], seen["of_those_with_reasoning"]) == (2, 2, 1), "a reply without a tool call does not count"
    mixed = summary(rows + [{**rows[0], "settings": {"think": "low"}}])
    assert (mixed["models_and_settings"], mixed["questions_finished_twice"]) == (2, 1), mixed
    assert (s["kept"]["read_tokens"], s["kept"]["full_rereads"], s["kept"]["score"], s["kept"]["est_secs"]) == (100, 0, 2, 42), s["kept"]
    assert (s["dropped"]["read_tokens"], s["dropped"]["full_rereads"], s["dropped"]["score"], s["dropped"]["est_secs"]) == (900, 1, 1, 44), s["dropped"]
    timed = lambda **more: [{**rows[1], "chunk": i, "loop_secs": 0, **{p: {**call(9, 9, True), "secs": 2, **more} for p in POLICIES}} for i in range(10)]
    assert [summary(timed(**more))["kept"]["est_secs"] for more in ({}, {"complete": True})] == [15, 20], "only the old rows timed the wait"
    base = {"model": "m", "chunk": 1, "history_sha256": "h1", "settings": {"think": "low"}}
    order = [{**base, "first": "kept", "kept": call(1000, 100, True), "dropped": call(900, 900, False)},
             {**base, "first": "dropped", "kept": call(1000, 120, True), "dropped": call(900, 900, False)}]
    o = order_summary(order)
    assert (o["rows"], o["pairs"], o["rows_outside_a_pair"]) == (2, 1, 0), o

    # an answer cut at the output limit is no complete answer and no pass; it stays in the operational count
    cut_off, empty = {**call(9, 9, False), "done_reason": "length"}, {**call(9, 9, False), "no_answer": True, "done_reason": "stop"}
    assert rates([{**call(9, 9, True), "done_reason": "stop"}, cut_off, empty]) == {"complete": 1, "cut": 1, "quality": "1/1", "operational": "1/3"}
    assert (s["kept"]["all"]["operational"], s["dropped"]["all"]["operational"], s["kept"]["limit"]["quality"]) == ("2/2", "1/2", "1/1"), s
    assert shortfall(rows, 2) is None and "2 finished, expected 3" in shortfall(rows, 3) and "0 finished" in shortfall([], 1)
    assert "more than one" in shortfall(rows + [{**rows[0], "chunk": 9, "settings": {"think": "low"}}], 2)

    # the cut histories and their order checks must be the run's own
    turn = lambda n: {"role": "assistant", "content": str(n)}
    traces = [{"model": "m", "chunk": c, "history": [{"role": "user", "content": str(c)}, turn(1), turn(2), turn(3)]} for c in (1, 2, 3)]
    ran = [{"model": "m", "chunk": t["chunk"], "pass_kept": True, "settings": {"think": "low", "steps": 8}, "trace_sha256": history_sha(t["history"])} for t in traces]
    cuts = [{"model": "m", "chunk": t["chunk"], "settings": {"think": "low", "steps": 2}, "history_sha256": history_sha(t["history"][:3])} for t in traces]
    both = lambda r, **more: [{**r, "first": p, **more} for p in POLICIES]
    controls = both(cuts[0]) + both(cuts[1])
    lacks = lambda cuts=cuts, controls=controls, ran=ran, traces=traces: cut_shortfall(ran, traces, cuts, controls, 3, 2)
    assert lacks() is None, lacks()
    assert "2 finished, expected 3" in lacks(cuts=cuts[:2]) and "1 order checks, expected 2" in lacks(controls=controls[:3])
    assert "2 order rows" in lacks(controls=both(cuts[0]) + both(cuts[1], history_sha256="other")), "a control of another history"
    assert "2 order rows" in lacks(controls=both(cuts[0]) + both(cuts[0], history_sha256="other")), "two controls of one question"
    assert "2 order rows" in lacks(controls=both(cuts[0]) + both(cuts[1], model="n")), "a control of another model"
    for change in ({"settings": {"think": False, "steps": 2}}, {"settings": {"think": "low", "steps": 8}}, {"history_sha256": "other"}, {"model": "n"}):
        assert "1 cut rows are not from this run" in lacks(cuts=cuts[:2] + [{**cuts[2], **change}]), change
    assert "1 are repeated" in lacks(cuts=cuts + cuts[:1]) and "3 cut rows" in lacks(traces=[]), "a row twice, no saved histories"
    again = {"model": "m", "chunk": 1, "history": traces[0]["history"][:2] + [turn(9), turn(9)]}  # question 1 asked twice
    second = {**ran[0], "trace_sha256": history_sha(again["history"])}
    cut_again = {**cuts[0], "history_sha256": history_sha(again["history"][:3])}
    assert "more than once" in lacks(ran=ran + [second], traces=traces + [again], cuts=cuts[:2] + [cut_again]), "three cuts of two questions"
    assert "1 questions finished more than once" in shortfall(ran + [second], 3)
    assert "1 cut rows" in lacks(ran=[{**ran[0], "trace_sha256": "other"}] + ran[1:]), "a history of another attempt"

    # what makes no pair: the same order twice, another history, another thinking level, another model, no hash
    kept_first, dropped_first = order
    for label, bad in (("same order twice", [kept_first, kept_first]),
                       ("histories with other hashes", [kept_first, {**dropped_first, "history_sha256": "h2"}]),
                       ("other thinking level", [kept_first, {**dropped_first, "settings": {"think": False}}]),
                       ("other model", [kept_first, {**dropped_first, "model": "n"}]),
                       ("no history hash", [{k: v for k, v in r.items() if k != "history_sha256"} for r in order]),
                       ("three rows", order + [kept_first])):
        o_bad = order_summary(bad)
        assert (o_bad["pairs"], o_bad["rows_outside_a_pair"]) == (0, len(bad)), (label, o_bad)
        assert o_bad["kept_first"]["calls"] == 0 and o_bad["kept_answer_both_orders"]["same"] == 0, (label, o_bad)
    assert order_summary(order + [{**kept_first, "chunk": 2}])["rows_outside_a_pair"] == 1
    assert (o["kept_first"]["read_tokens"], o["kept_second"]["read_tokens"], o["dropped_first"]["calls"], o["pairs"]) == (100, 120, 1, 1), o
    assert o["kept_answer_both_orders"] == {"same": 1, "different": 0, "not_comparable": 0} and o["kept_warm_read"] == 2, o

    # two answers that differ after their first 400 characters: with the hash they differ, with cut copies alone it is not known
    right, wrong = "x" * 400 + " the flag is --right", "x" * 400 + " the flag is --wrong"
    full = lambda text, ok: {**call(10, 5, ok), "answer": text, "answer_sha256": sha(text)}
    cut = lambda text, ok: {**call(10, 5, ok), "answer": text[:400]}
    pair = lambda make: [{**base, "first": "kept", "kept": make(right, True), "dropped": make(right, True)},
                         {**base, "first": "dropped", "kept": make(wrong, False), "dropped": make(right, True)}]
    o = order_summary(pair(full))
    assert o["kept_answer_both_orders"] == {"same": 0, "different": 1, "not_comparable": 0} and o["kept_pass_differs"] == 1, o
    assert o["dropped_answer_both_orders"]["same"] == 1 and o["dropped_pass_differs"] == 0, o
    assert order_summary(pair(cut))["kept_answer_both_orders"] == {"same": 0, "different": 0, "not_comparable": 1}
    assert same({"answer": "short"}, {"answer": "short"}) is True and same({"answer": "a"}, {"answer": "b"}) is False

    # which saved histories the order check may use
    hist = lambda chunk, tools: {"model": "m", "chunk": chunk, "history": [{"role": "assistant"}] + [{"role": "tool", "content": str(tools)}] * tools}
    row = lambda chunk, limit, **more: {"model": "m", "chunk": chunk, "pass_kept": False, "pass_dropped": False, "reached_limit": limit, **more}
    first, second = hist(3, 2), hist(3, 4)
    rows = [row(1, False, calls=1),                                           # answered by itself: its old history is stale
            {"model": "m", "chunk": 2, "pass_kept": None, "pass_dropped": None},  # only a failed attempt
            row(3, True, history_sha256=history_sha(second["history"])),      # asked twice: the second history is the row's
            row(4, True, calls=2, turns=1),                                   # no hash, one history with the row's counts
            row(5, True, calls=2, turns=1),                                   # no hash, two histories
            row(6, True, calls=9, turns=1),                                   # no hash, counts do not fit
            {**row(7, True, calls=2, turns=1), "model": "other"}]
    histories = [hist(1, 1), hist(2, 1), first, second, hist(4, 2), hist(5, 2), hist(5, 2), hist(6, 2), hist(7, 2)]
    use, left_out = eligible(rows, histories, "m")
    assert [h["chunk"] for h in use] == [3, 4] and use[0] is second, [h["chunk"] for h in use]
    assert set(left_out) == {1, 2, 5, 6, 7} and "did not reach" in left_out[1] and "no finished row" in left_out[2], left_out
    assert totals([{**call(10, 5, True), "done_reason": "length"}, call(10, 5, True)])["cut_at_output_limit"] == 1
    print("all checks passed")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        selfcheck()
        sys.exit()
    if sys.argv[1] == "expect":
        path = Path(sys.argv[2])
        load = lambda p: [json.loads(line) for line in open(p)] if p.exists() else []
        numbers = [int(n) for n in sys.argv[3:]]
        if path.name.endswith(".cut.jsonl"):
            run = path.with_name(path.name.replace(".cut.jsonl", ".jsonl"))
            missing = cut_shortfall(load(run), load(run.with_suffix(".traces.jsonl")), load(path), load(path.with_suffix(".order.jsonl")), *numbers)
        else:
            missing = shortfall(load(path), *numbers)
        sys.exit(f"{path.name}: {missing}" if missing else 0)
    path = Path(sys.argv[1])
    print(json.dumps(summary([json.loads(line) for line in open(path)]), indent=1))
    order = path.with_suffix(".order.jsonl")
    if order.exists():
        print(json.dumps(order_summary([json.loads(line) for line in open(order)]), indent=1))
