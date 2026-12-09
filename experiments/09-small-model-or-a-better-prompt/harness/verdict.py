"""The verdict rule of design §7, written before any collection data exists.

Unit: the request (40). A request's score in a condition = the share of its 3 runs that came out faithful AND meeting
the drafting criteria ("primary"). For a comparison X vs Y: per-request difference X - Y (in points), the mean, a 95%
bootstrap interval over requests (10,000 resamples, fixed seed) and the exact two-sided sign test on the requests whose
difference is not zero.

  X better      mean >= +15 points, interval lower bound > 0 and sign test p < 0.05
  Y better      the mirror
  practical tie the whole interval inside +-15 points
  otherwise     a scoped verdict: "the difference lies between L and U points"

Input: an iterable of dicts {"condition", "prompt_id", "rep", "primary": bool}. No data is read here. Before any score
is computed, check_rows() demands exactly one row for every condition x frozen request x run 1, 2 and 3, with a
boolean score: a missing, duplicated or unknown row, or a score that is not True/False, stops the verdict (added 08/12
after an external review fed it 200 of the 600 rows, then the same rows three times, and it published both).
"""
import math
import random
from collections import Counter, defaultdict

COMPARISONS = [("D", "A"), ("D", "CR"), ("D", "B"), ("D", "C"), ("A", "B")]   # the first is the main question
CONDITIONS = ("A", "B", "C", "CR", "D")
REPS = (1, 2, 3)
N_PROMPTS = 40
MARGIN = 15.0
RESAMPLES = 10_000
SEED = 20261208


class IncompleteRows(ValueError):
    pass


def check_rows(rows, prompt_ids, conditions=CONDITIONS, reps=REPS, n_prompts=N_PROMPTS):
    rows = list(rows)
    ids = list(prompt_ids)
    if len(ids) != n_prompts or len(set(ids)) != len(ids):
        raise IncompleteRows(f"expected {n_prompts} distinct request ids, got {len(ids)} ({len(set(ids))} distinct)")
    problems = []
    for i, r in enumerate(rows):
        if set(r) < {"condition", "prompt_id", "rep", "primary"}:
            problems.append(f"row {i}: missing fields {sorted({'condition', 'prompt_id', 'rep', 'primary'} - set(r))}")
        elif not isinstance(r["primary"], bool):
            problems.append(f"row {i}: score {r['primary']!r} is not True/False")
        elif type(r["rep"]) is not int:
            problems.append(f"row {i}: run {r['rep']!r} is not an integer")
    if problems:
        raise IncompleteRows(f"{len(problems)} bad row(s): {problems[:5]}")
    want = {(c, p, k) for c in conditions for p in ids for k in reps}
    count = Counter((r["condition"], r["prompt_id"], r["rep"]) for r in rows)
    missing = sorted(want - set(count))
    extra = sorted(set(count) - want)
    dup = sorted(k for k, n in count.items() if n > 1)
    if missing or extra or dup:
        raise IncompleteRows(f"{len(rows)} rows for {len(want)} expected: {len(missing)} missing {missing[:3]}, "
                             f"{len(dup)} duplicated {dup[:3]}, {len(extra)} unknown {extra[:3]}")
    return rows


def scores(rows):
    """Number of runs per (condition, request) that came out primary: an integer from 0 to len(REPS)."""
    by = defaultdict(int)
    for r in rows:
        by[(r["condition"], r["prompt_id"])] += bool(r["primary"])
    return dict(by)


def sign_test(diffs):
    pos = sum(d > 0 for d in diffs); neg = sum(d < 0 for d in diffs); n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, p)


def bootstrap_sums(diffs, resamples=RESAMPLES, seed=SEED):
    """Integer sums of resampled per-request differences (counts of runs), sorted; the 2.5% and 97.5% positions."""
    rng = random.Random(seed); n = len(diffs)
    sums = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(resamples))
    return sums[int(0.025 * resamples)], sums[int(0.975 * resamples) - 1]


def compare(sc, x, y, prompt_ids, n_reps=len(REPS)):
    """Every threshold is tested on integers (changed 08/12 after an external review: the same per-request advantage
    gave a mean of 15.000 points one way and 14.999999999999996 the other, and two different verdicts).
    In points, a sum S of per-request differences in runs is 100 * S / (n_reps * n); "mean >= 15 points" is
    100 * S >= 15 * n_reps * n, and the same holds for the interval bounds. Points are only for display."""
    diffs = [sc.get((x, p), 0) - sc.get((y, p), 0) for p in prompt_ids]
    n = len(diffs)
    S = sum(diffs)
    lo, hi = bootstrap_sums(diffs)
    p = sign_test(diffs)
    unit = n_reps * n                                # 100 * sum / unit = points
    edge = int(MARGIN) * unit
    assert MARGIN == int(MARGIN)
    if 100 * S >= edge and lo > 0 and p < 0.05:
        v = f"{x} better than {y}"
    elif 100 * S <= -edge and hi < 0 and p < 0.05:
        v = f"{y} better than {x}"
    elif 100 * lo >= -edge and 100 * hi <= edge:
        v = "practical tie"
    else:
        v = f"the difference lies between {100 * lo / unit:+.1f} and {100 * hi / unit:+.1f} points"
    return {"x": x, "y": y, "n": n, "mean": round(100 * S / unit, 2), "ci95": [round(100 * lo / unit, 2),
            round(100 * hi / unit, 2)], "sum_runs": S, "ci95_sum_runs": [lo, hi], "sign_p": round(p, 5),
            "nonzero": sum(d != 0 for d in diffs), "verdict": v}


def all_verdicts(rows, prompt_ids, **kw):
    rows = check_rows(rows, prompt_ids, **kw)
    sc = scores(rows)
    n_reps = len(kw.get("reps", REPS))
    return [compare(sc, x, y, list(prompt_ids), n_reps) for x, y in COMPARISONS]


if __name__ == "__main__":
    # self-check with synthetic rows (no experiment data): D clearly better than A, D tied with CR
    ids = [f"p{i}" for i in range(40)]
    rng = random.Random(1)
    rows = []
    for p in ids:
        for rep in REPS:
            rows += [{"condition": "A", "prompt_id": p, "rep": rep, "primary": rng.random() < 0.3},
                     {"condition": "D", "prompt_id": p, "rep": rep, "primary": rng.random() < 0.9},
                     {"condition": "CR", "prompt_id": p, "rep": rep, "primary": rng.random() < 0.9},
                     {"condition": "B", "prompt_id": p, "rep": rep, "primary": rng.random() < 0.85},
                     {"condition": "C", "prompt_id": p, "rep": rep, "primary": rng.random() < 0.5}]
    for v in all_verdicts(rows, ids):
        print(v)
    assert sign_test([1] * 10) < 0.01 and sign_test([1, -1] * 5) == 1.0

    def refused(bad):
        try:
            all_verdicts(bad, ids)
        except IncompleteRows as e:
            return str(e)
        raise AssertionError("an invalid row set was accepted")
    print("run 1 only:", refused([r for r in rows if r["rep"] == 1]))
    print("run 1 three times:", refused([r for r in rows if r["rep"] == 1] * 3))
    print("one row missing:", refused(rows[1:]))
    print("one row twice:", refused(rows + rows[:1]))
    print("score 1 instead of True:", refused([{**rows[0], "primary": 1}] + rows[1:]))
    print("score None:", refused([{**rows[0], "primary": None}] + rows[1:]))
    print("run 4:", refused(rows + [{**rows[0], "rep": 4}]))
    print("unknown condition:", refused(rows + [{**rows[0], "condition": "E"}]))
    print("39 requests:", refused([r for r in rows if r["prompt_id"] != "p0"]))

    # the external review's case: the same advantage (one run more on 18 requests, a tie on 22) at two score levels
    def level(base):
        out = []
        for i, p in enumerate(ids):
            d_runs = base + (1 if i < 18 else 0)
            for c, k_true in (("D", d_runs), ("A", base), ("B", 1), ("C", 1), ("CR", 1)):
                out += [{"condition": c, "prompt_id": p, "rep": k, "primary": k <= k_true} for k in REPS]
        return out
    hi_lvl, lo_lvl = all_verdicts(level(2), ids)[0], all_verdicts(level(0), ids)[0]
    print("same advantage, high level:", hi_lvl["mean"], hi_lvl["ci95"], hi_lvl["verdict"])
    print("same advantage, low level: ", lo_lvl["mean"], lo_lvl["ci95"], lo_lvl["verdict"])
    assert hi_lvl["verdict"] == lo_lvl["verdict"] == "D better than A" and hi_lvl["mean"] == 15.0
    print("verdict.py self-check passed")
