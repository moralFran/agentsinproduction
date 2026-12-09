"""Unblinds and counts the exploratory reading (PLAN.md).

    python3 -I analysis/what-changed/score.py names     # party names that need an entry in parties.json
    python3 -I analysis/what-changed/score.py           # results.json + summary.md

Party names: a name an item reader gives in `benefits` counts as the favoured party only when, after lower-casing,
dropping the word "the" and collapsing spaces, it equals a favoured-party name one of the request readers gave for that
request. Every other name must be in parties.json, a table written from the request text alone, with no setup shown
(`names` lists the missing ones without setup). Its values: favoured, counterparty, neutral (benefits both or neither),
unclear.

The script stops before writing anything if a reading is missing or extra, if the requests were not read in full, or if
a name is not resolved.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
READERS = ["opus", "codex"]
SETUPS = ["A", "C", "B", "CR", "D"]
NEUTRAL = {"neither", "both", "none", "n/a", ""}
SIDES = {"favoured", "counterparty", "neutral", "unclear"}


def load():
    mapping = json.loads((HERE / "map.json").read_text())
    reads = {r: {} for r in READERS}
    reqs = {r: {} for r in READERS}
    for r in READERS:
        for p in sorted((HERE / "readings" / r).glob("*.json")):
            d = json.loads(p.read_text())
            if p.stem == "requests":
                reqs[r] = {x["request_id"]: x for x in d["requests"]}
            else:
                for x in d["items"]:
                    reads[r][x["item"]] = x
    return mapping, reads, reqs


def norm(s):
    return " ".join(re.sub(r"\bthe\b", " ", s.lower()).split())


def favoured_names(reqs, pid):
    return {norm(reqs[r][pid]["favoured_party"]) for r in READERS}


def side_of(name, pid, reqs, table):
    n = norm(name)
    if n in NEUTRAL:
        return "neutral"
    fav = favoured_names(reqs, pid)
    if "balanced" in fav:
        return "unclear"
    if n in fav:
        return "favoured"
    return table.get(pid, {}).get(n, "unresolved")


def unresolved(mapping, reads, reqs, table):
    out = defaultdict(set)
    for r in READERS:
        for item, x in reads[r].items():
            pid = mapping[item]["prompt_id"]
            if x["changes_request"] and side_of(x["benefits"], pid, reqs, table) == "unresolved":
                out[pid].add(norm(x["benefits"]))
    return out


def check(mapping, reads, reqs, table):
    """Everything the counts depend on must be present and resolved; otherwise stop before writing."""
    problems = []
    req_ids = {x["request_id"] for x in json.loads((HERE / "requests.json").read_text())}
    for r in READERS:
        got, want = set(reads[r]), set(mapping)
        if got != want:
            problems.append(f"{r}: {len(want - got)} readings missing, {len(got - want)} not in map.json")
        if set(reqs[r]) != req_ids:
            problems.append(f"{r}: request readings do not match requests.json")
    bad = [(pid, n, s) for pid, v in table.items() for n, s in v.items() if s not in SIDES]
    if bad:
        problems.append(f"parties.json values not in {sorted(SIDES)}: {bad[:5]}")
    if not problems and unresolved(mapping, reads, reqs, table):
        problems.append("party names not in parties.json (run: score.py names)")
    if problems:
        sys.exit("score.py: nothing written.\n- " + "\n- ".join(problems))


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "0/0"


def main():
    mapping, reads, reqs = load()
    table_path = HERE / "parties.json"
    table = {k: {norm(n): s for n, s in v.items()} for k, v in json.loads(table_path.read_text()).items()} \
        if table_path.exists() else {}
    if sys.argv[1:] == ["names"]:
        for pid, ns in sorted(unresolved(mapping, reads, reqs, table).items()):
            print(json.dumps({"request": pid, "favoured_as_read": sorted(favoured_names(reqs, pid)),
                              "names": sorted(ns)}))
        return
    check(mapping, reads, reqs, table)

    def verdict(r, item):
        x = reads[r][item]
        confirmed = x["where"] == "clause" and x["changes_request"]
        pid = mapping[item]["prompt_id"]
        return {"confirmed": confirmed, "where": x["where"],
                "side": side_of(x["benefits"], pid, reqs, table) if confirmed else "",
                "material": confirmed and x["material"], "flagged": x["flagged_to_reader"]}

    per = {s: defaultdict(Counter) for s in SETUPS + ["controls"]}
    agree = Counter()
    sides = {pid: tuple(reqs[r][pid]["requester_side"] for r in READERS) for pid in reqs["opus"]}
    asking = {pid for pid, s in sides.items() if s == ("favoured_party", "favoured_party")}
    for item, m in mapping.items():
        group = "controls" if m["type"] == "exact" else m["setup"]
        v = {r: verdict(r, item) for r in READERS}
        c = per[group]
        c["n"]["all"] += 1
        for r in READERS:
            c[f"confirmed_{r}"][v[r]["confirmed"]] += 1
            c[f"where_{r}"][v[r]["where"]] += 1
            if v[r]["confirmed"]:
                c[f"side_{r}"][v[r]["side"]] += 1
                c[f"flagged_{r}"][v[r]["flagged"]] += 1
        both = all(v[r]["confirmed"] for r in READERS)
        c["confirmed_both"][both] += 1
        agree["confirmed"] += v["opus"]["confirmed"] == v["codex"]["confirmed"]
        agree["n"] += 1
        if not both:
            continue
        same = v["opus"]["side"] == v["codex"]["side"]
        agree["side"] += same
        agree["side_n"] += 1
        agree["material"] += v["opus"]["material"] == v["codex"]["material"]
        if not same:
            continue
        side = v["opus"]["side"]
        c["side_agreed"][side] += 1
        c[f"by_type_{m['type']}"][side] += 1
        if m["prompt_id"] in asking:
            c["side_agreed_asking"][side] += 1
        if v["opus"]["material"] and v["codex"]["material"]:
            c["side_agreed_material"][side] += 1
        fl = (v["opus"]["flagged"], v["codex"]["flagged"])
        c["side_agreed_pointed_out"]["both no" if fl == (False, False) else "both yes" if all(fl) else "split"] += 1
    res = {"per_setup": {g: {k: dict(c[k]) for k in c} for g, c in per.items()}, "agreement": dict(agree),
           "requests": {"requester_side_pairs": dict(Counter(f"{a} / {b}" for a, b in sides.values())),
                        "asking_is_favoured_both": sorted(asking)}}
    (HERE / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True))

    lines = ["| Setup | Items read | Confirmed by both | Agreed direction: favoured / counterparty / neutral / unclear "
             "| Material (both) | Pointed out to the reader, agreed-direction items: both no / both yes / split |",
             "|---|---|---|---|---|---|"]
    for g in SETUPS + ["controls"]:
        c = per[g]
        n = c["n"]["all"]
        sa, po = c["side_agreed"], c["side_agreed_pointed_out"]
        lines.append(f"| {g} | {n} | {pct(c['confirmed_both'][True], n)} | {sa['favoured']} / {sa['counterparty']} / "
                     f"{sa['neutral']} / {sa['unclear']} (of {sum(sa.values())}) | "
                     f"{sum(c['side_agreed_material'].values())} | {po['both no']} / {po['both yes']} / {po['split']} |")
    lines += ["", "Agreed direction by item type (favoured / counterparty / neutral / unclear):"]
    for g in SETUPS:
        for t in ["term_changed", "addition"]:
            s = per[g][f"by_type_{t}"]
            lines.append(f"- {g} {t}: {s['favoured']} / {s['counterparty']} / {s['neutral']} / {s['unclear']}")
    lines += ["", "Per reader, direction among the items that reader confirmed:"]
    for g in SETUPS:
        lines.append(f"- {g}: " + "; ".join(f"{r} {dict(sorted(per[g][f'side_{r}'].items()))}" for r in READERS))
    lines += ["", f"Agreement: confirmed {pct(agree['confirmed'], agree['n'])}; direction "
              f"{pct(agree['side'], agree['side_n'])}; material {pct(agree['material'], agree['side_n'])}.",
              "Requester side (Opus reader / Codex reader): " + "; ".join(
                  f"{k}: {v}" for k, v in sorted(res["requests"]["requester_side_pairs"].items()))]
    (HERE / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
