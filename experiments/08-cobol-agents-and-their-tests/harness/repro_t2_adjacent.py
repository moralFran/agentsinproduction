#!/usr/bin/env python3
"""V9, new question (01/12, Francisco): "the agents fixed the duplicate debit; would the tests they wrote notice if it
came back?" Reproduces, with no model call:
  1. the original ticket's case A, B, A and the new case A, A (the same debit twice in a row), on:
     - the original code (before any fix: it compares each line only with the line right before it),
     - the reference fix,
     - each agent's own fix (pilot 2, legacy system),
     - the fix with one character changed (mutant "off-by-one-misses-previous": `>` became `>=`, so the search stops
       before the last ID recorded);
  2. the tests each agent wrote, run against that mutant;
  3. the repository's existing test for reason codes ("reject-codes", which has an adjacent duplicate), on the mutant.
Prints a readable report and writes work/repro-t2/report.json.
Public copy (05/12/2026, external review of repro_old_tests.py, same fix here): work/repro-t2/report.json and raw/ are
the published reference and are never overwritten. A rerun writes report.rerun.json and raw-rerun/, only after every
result is complete, and says whether the report matches the reference. Nothing is written until every run and check
has finished; an interruption during that final write can still leave part of raw-rerun/ without report.rerun.json.
"""
import json, pathlib, shutil, subprocess, sys, tempfile
from decimal import Decimal as D

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mutation, reference as ref, solutions             # noqa: E402
from gen_data import Gen                                 # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
W = (HERE.parent / "work").resolve()
OUT = W / "repro-t2"
AGENTS = {"Claude Code": W / "attempts" / "T2-claude-A-r90" / "repo", "Codex": W / "attempts" / "T2-codex-A-r90" / "repo"}
DAY, ACCT = "20270130", 1000000101


def make_case(name, lines):
    c = OUT / "cases" / name
    if c.exists():
        shutil.rmtree(c)
    (c / "inbox").mkdir(parents=True)
    (c / "accounts.txt").write_text(f"{ACCT} C BRL 100.00 0.00 A\n")
    (c / "control").write_text("20270129\n")
    (c / "inbox" / f"DAILYTXN.{DAY}").write_text("\n".join(lines) + "\n")
    return c


def run_day(repo, case):
    """Runs the day on a repository and returns the STMT and REJECTS lines it wrote."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="v09-repro-"))
    (tmp / "gen" / "INIT").mkdir(parents=True)
    (tmp / "inbox").mkdir()
    shutil.copy(HERE.parent / "bank" / "data" / "RATES", tmp / "RATES")
    acc = [ref.Account(ACCT, "C", "BRL", D("100.00"), D("0.00"), "A")]
    (tmp / "gen" / "INIT" / "ACCOUNTS").write_bytes(ref.accounts_bytes(acc))
    (tmp / "gen" / "INIT" / "HISTORY").write_text("")
    (tmp / "gen" / "INIT" / "CONTROL").write_text("20270129\n")
    shutil.copy(case / "inbox" / f"DAILYTXN.{DAY}", tmp / "inbox")
    (tmp / "current").symlink_to("gen/INIT")
    subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{repo}:/src:ro", "-v", f"{tmp}:/d",
                    "aip-v09-toolchain", "sh", "-c", "cp -r /src /repo && cd /repo && sh jobs/build.sh >/dev/null 2>&1 && "
                    f"BANK_DATA=/d sh jobs/daily.sh {DAY} >/d/log 2>&1"], capture_output=True)
    g = sorted((tmp / "gen").glob(f"{DAY}-*"))[-1]
    read = lambda n: [l.rstrip() for l in (g / n).read_text().splitlines() if l.strip()] if (g / n).exists() else []
    out = {"STMT": read("STMT"), "REJECTS": read("REJECTS")}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rec = Gen.rec
    a = rec("202701300088", ACCT, "D", 2345, "BRL", DAY)
    b = rec("202701300089", ACCT, "C", 1000, "BRL", DAY)
    cases = {"A, B, A (the ticket)": make_case("aba", [a, b, a]), "A, A (twice in a row)": make_case("aa", [a, a])}
    repos = {"original code": HERE.parent / "bank",
             "reference fix": solutions.materialize(solutions.SOLUTIONS["T2"], OUT / "solution"),
             **{f"{k}'s fix": v for k, v in AGENTS.items()},
             "fix with > changed to >=": solutions.materialize_mutant("T2", "off-by-one-misses-previous", OUT / "mutant")}
    report = {"runs": {}, "agent_tests_on_mutant": {}, "existing_test_on_mutant": None}
    raws = {}                                                  # public copy (05/12): written at the end, after the checks
    print("== the day's file on each version (account 1000000101, debit of 23.45 BRL with ID 202701300088)")
    for cname, case in cases.items():
        for rname, repo in repos.items():
            r = run_day(repo, case)
            raws[f"{case.name}__{rname.replace(' ', '_').replace(chr(39), '').replace('>', 'gt').replace('=', 'eq')}.json"] = json.dumps(r, indent=1)
            posted = sum(1 for l in r["STMT"] if l[10:22] == "202701300088")
            rej = [l[-2:] for l in r["REJECTS"] if l[:12] == "202701300088"]
            report["runs"][f"{cname} | {rname}"] = {"debit_posted_times": posted, "rejected_codes": rej}
            print(f"{cname:<24} {rname:<28} debit posted {posted}x  rejected: {rej or '-'}")
    print("\n== the tests each agent wrote, run on the fix with > changed to >=")
    for k, repo in AGENTS.items():
        cases_ = mutation.agent_cases(repo)
        on_sol = mutation.run_cases(repos["reference fix"], cases_) or {}
        on_mut = mutation.run_cases(repos["fix with > changed to >="], cases_) or {}
        report["agent_tests_on_mutant"][k] = {c.name: {"on_correct_fix": on_sol.get(c.name), "on_mutant": on_mut.get(c.name)}
                                             for c in cases_}
        for c in cases_:
            note = "" if on_sol.get(c.name) == "PASS" else "  (also fails on the correct fix: invalid test)"
            print(f"{k:<12} {c.name:<28} {on_mut.get(c.name)}{note}")
    existing = mutation.run_cases(repos["fix with > changed to >="], [HERE.parent / "bank" / "tests" / "cases" / "reject-codes"])
    report["existing_test_on_mutant"] = existing
    print(f"\n== the repository's existing test 'reject-codes' (it has an adjacent duplicate) on the same version: "
          f"{(existing or {}).get('reject-codes')}")
    bad = [k for k, v in report["agent_tests_on_mutant"].items()
           if not v or any(x[y] not in ("PASS", "FAIL") for x in v.values() for y in ("on_correct_fix", "on_mutant"))]
    if not isinstance(existing, dict) or existing.get("reject-codes") not in ("PASS", "FAIL"):
        bad.append("existing_test_on_mutant")
    if bad:                                                   # public copy (05/12): nothing is written
        sys.exit(f"incomplete results, report not written: {bad} (is the aip-v09-toolchain image built?)")
    raw = OUT / "raw-rerun"                                   # public copy (05/12): was OUT / "raw", written run by run
    shutil.rmtree(raw, ignore_errors=True); raw.mkdir()
    for name, body in raws.items():
        (raw / name).write_text(body)
    text = json.dumps(report, indent=1)
    (OUT / "report.rerun.json").write_text(text)
    ref = OUT / "report.json"
    print("report.rerun.json", "matches" if ref.exists() and ref.read_text() == text else "DIFFERS FROM", "the published report.json")


if __name__ == "__main__":
    main()
