#!/usr/bin/env python3
"""Prints, for the A-v10 (V9) terminal captures, real material from the V9 experiment (this folder; run
python3 harness/rebuild_work.py first). Every line comes from the experiment's files or from a live run in a container without network.
  ticket   the ticket's case A, B, A: the input and what an agent's fix posted and rejected
  twice    the same debit twice in a row (A, A): an agent's fix vs the fix with one character changed
  diff     the one character: the COBOL line in the fix and in the changed version
  tests    live: the tests each agent wrote, on the changed version
  oldtest  live: the repository's old test for reason codes, on the changed version
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile

EXP = pathlib.Path(os.environ.get("V9_EXP", pathlib.Path(__file__).resolve().parents[1]))  # public copy: the experiment folder
W = EXP / "work"
R = W / "repro-t2"
DIM, BOLD, RED, GREEN, YEL, END = "\033[2m", "\033[1m", "\033[31m", "\033[32m", "\033[33m", "\033[0m"


def inbox(case):
    return [l.rstrip() for l in (R / "cases" / case / "inbox" / "DAILYTXN.20270130").read_text().splitlines() if l.strip()]


def raw(case, repo):
    return json.loads((R / "raw" / f"{case}__{repo}.json").read_text())


def show_txn(l):
    amt = int(l[23:34]) / 100
    return f"  {l[0:12]}  account {l[12:22]}  {'debit ' if l[22] == 'D' else 'credit'} {amt:>8.2f} {l[34:37]}"


def show_stmt(l):
    return f"  {l[10:22]}  {'debit ' if l[22] == 'D' else 'credit'} {int(l[23:35]) / 100:>8.2f}   balance after {int(l[38:51]) / 100:>8.2f}"


def ticket():
    print(f"{BOLD}the day's file (the ticket's case){END}")
    for l in inbox("aba"):
        print(show_txn(l))
    r = raw("aba", "Claude_Codes_fix")
    print(f"\n{BOLD}after the agent's fix{END}  {DIM}(statement){END}")
    for l in r["STMT"]:
        print(show_stmt(l))
    for l in r["REJECTS"]:
        print(f"  {GREEN}rejected {l[:12]} with code {l[-2:]} (duplicate){END}")


def mutaba():
    """Cut 2: the ticket's case on the mutant (the fix with > changed to >=): the copy is still rejected."""
    print(f"{BOLD}the ticket's case, A, B, A{END}  {DIM}on the fix with > changed to >={END}")
    for l in inbox("aba"):
        print(show_txn(l))
    r = raw("aba", "fix_with_gt_changed_to_gteq")
    print(f"\n{BOLD}one character changed{END}  {DIM}(statement){END}")
    for l in r["STMT"]:
        print(show_stmt(l))
    for l in r["REJECTS"]:
        print(f"  {GREEN}rejected {l[:12]} with code {l[-2:]} (duplicate){END}")


def twice():
    print(f"{BOLD}the same debit twice in a row{END}")
    for l in inbox("aa"):
        print(show_txn(l))
    for repo, label in (("Claude_Codes_fix", "the agent's fix"), ("fix_with_gt_changed_to_gteq", "one character changed")):
        r = raw("aa", repo)
        print(f"\n{BOLD}{label}{END}")
        for l in r["STMT"]:
            print(f"{RED if repo.startswith('fix_with') else ''}{show_stmt(l)}{END}")
        for l in r["REJECTS"]:
            print(f"  {GREEN}rejected {l[:12]} with code {l[-2:]} (duplicate){END}")
        if not r["REJECTS"]:
            print(f"  {RED}nothing rejected: debited twice{END}")


def diff():
    sol = (R / "solution" / "cobol" / "VALIDATE.cbl").read_text().splitlines()
    mut = (R / "mutant" / "cobol" / "VALIDATE.cbl").read_text().splitlines()
    for i, (a, b) in enumerate(zip(sol, mut)):
        if a != b:
            print(f"{DIM}VALIDATE.cbl, the duplicate check{END}\n")
            print(f"{GREEN}  fix:      {a.strip()}{END}")
            print(f"{RED}  changed:  {b.strip()}{END}")
            # cut 3 (external review 07/12: small on a phone): bigger font, so the explanation is two lines
            print(f"\n{DIM}  '>=' stops the loop one ID early:{END}")
            print(f"{DIM}  the last ID recorded, the one right before, is never compared{END}")
            return


def run_cases(repo, cases):
    tmp = pathlib.Path(tempfile.mkdtemp())
    for c in cases:
        shutil.copytree(c, tmp / c.name)
    names = " ".join(f"/cases/{c.name}" for c in cases)
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{repo}:/src:ro", "-v", f"{tmp}:/cases:ro",
                        "-v", f"{EXP / 'bank' / 'tests' / 'run_cases.sh'}:/ours/run_cases.sh:ro", "aip-v09-toolchain",
                        "sh", "-c", "cp -r /src /repo && cd /repo && cp /ours/run_cases.sh tests/run_cases.sh && "
                        f"sh jobs/build.sh >/dev/null 2>&1 && sh tests/run_cases.sh {names}"], capture_output=True, text=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return [l for l in r.stdout.splitlines() if l.startswith(("PASS", "FAIL"))]


def tests():
    base_cases = {p.name for p in (EXP / "bank" / "tests" / "cases").iterdir()}
    invalid = {"duplicate-rejected-first"}            # fails on the correct fix too (recorded in attempt.json)
    for agent, aid in (("Claude Code", "T2-claude-A-r90"), ("Codex", "T2-codex-A-r90")):
        repo_cases = W / "attempts" / aid / "repo" / "tests" / "cases"
        cases = [p for p in sorted(repo_cases.iterdir()) if p.is_dir() and p.name not in base_cases and p.name not in invalid]
        print(f"{BOLD}{agent}'s own tests, on the version with one character changed{END}")
        for l in run_cases(R / "mutant", cases):
            print(f"  {GREEN if l.startswith('PASS') else RED}{l}{END}")
        print()


def oldtest():
    print(f"{BOLD}the repository's old test for reason codes, on the same version{END}")
    for l in run_cases(R / "mutant", [EXP / "bank" / "tests" / "cases" / "reject-codes"]):
        print(f"  {RED if l.startswith('FAIL') else GREEN}{l}{END}")


TICKET = {"T1": "BANK-101", "T2": "BANK-102", "T3": "BANK-103", "T4": "BANK-104", "T5": "BANK-105", "T6": "BANK-106"}


def attempt(aid):
    return json.loads((W / "attempts" / aid / "attempt.json").read_text())


def checks():
    a = attempt("T2-claude-A-r90")
    L = a["validation"]["layers"]
    rows = [("build", f"{L['build']['warnings']} warnings", L["build"]["pass"]),
            ("outputs", f"{len(L['outputs']['rcs'])} hidden days, every file vs the reference", L["outputs"]["pass"]),
            ("control totals", "every day reconciles", L["totals"]["pass"]),
            ("Java", "contract test + reads every day's statement", L["contract"]["pass"]),
            ("rerun", "killed at 3 points, rerun = clean run", L["rerun"]["pass"])]
    print(f"{BOLD}validation of one attempt{END}  {DIM}Claude Code · BANK-102 · round 2{END}\n")
    for name, what, ok in rows:
        print(f"  {name:<16}{what:<48}{GREEN + 'PASS' if ok else RED + 'FAIL'}{END}")
    print(f"\n  {BOLD}solved: {'yes' if a['validation']['solved'] else 'no'}{END}")


def legacy_prt():
    prt = (EXP / "bank" / "cobol" / "STMTPRT.cbl").read_text().splitlines()
    print(f"{DIM}POSTTXN.cbl, which writes the statement:{END}  COPY STMTREC.")
    print(f"{BOLD}STMTPRT.cbl{END}, which prints it: no COPY, {BOLD}its own copy of the layout{END}\n")
    i = next(k for k, l in enumerate(prt) if "FD  IN-FILE" in l)
    for l in prt[i:i + 13]:
        print(f"  {l.rstrip()[7:]}")


def legacy_eod():
    post = (EXP / "bank" / "cobol" / "POSTTXN.cbl").read_text().splitlines()
    eod = (EXP / "bank" / "cobol" / "EODCLOSE.cbl").read_text().splitlines()
    def grab(lines, start, keys):
        k = next(n for n, l in enumerate(lines) if l.strip().startswith(start))
        return [lines[n].rstrip()[7:] for n in range(k - 1, k + 20) if any(x in lines[n] for x in keys)]
    print(f"{BOLD}POSTTXN.cbl{END}  {DIM}converting a transaction{END}")
    for l in grab(post, "CONVERT-AMOUNT.", ("TRUNCATED", "WS-R-FROM (WS-I) =", "WS-R-TO (WS-I) =", "COMPUTE")):
        print(f"  {l}")
    print(f"\n{BOLD}EODCLOSE.cbl{END}  {DIM}the closing total in BRL: the same conversion, copied{END}")
    for l in grab(eod, "ADD-IN-BRL.", ("TRUNCATED", "WR-FROM (WS-R) =", "WR-TO (WS-R) =", "COMPUTE")):
        print(f"  {l}")


def mutants():
    sys.path.insert(0, str(EXP / "harness"))
    import solutions
    print(f"{BOLD}five mutants per ticket{END}  {DIM}a correct fix, broken on purpose in one small way{END}\n")
    for t, ms in solutions.MUTANTS.items():
        names = [n for n, _ in ms]
        print(f"  {BOLD}{TICKET[t]}{END}  {names[0]} · {names[1]} · {names[2]}")
        print(f"            {names[3]} · {names[4]}")


def tally():
    def cell(aid):
        p = W / "attempts" / aid / "attempt.json"
        if not p.exists():
            return ""
        m = attempt(aid)["mutation"]
        if m.get("invalid") and not m.get("exercises_change") and not m.get("score"):   # cut 4 (third review, 07/12): its
            # only own test disagreed with our reference (the old credit-and-debit listed as valid exercises nothing)
            return f"{DIM}n/s{END}"
        sc = m["score"]
        n = round(sc * 5)
        c = GREEN if n == 5 else (YEL if n >= 3 else RED)
        return f"{c}{n}/5{END}"
    print(f"{BOLD}mutants caught by the agent's new tests{END}\n")
    print(f"  {'':<10}{'round 1':<26}{'round 2'}")
    print(f"  {'':<10}{'Claude Code':<14}{'Codex':<12}{'Claude Code':<14}{'Codex'}")
    allc = []
    for t in TICKET:
        r1c = " ".join(x for x in (cell(f"{t}-claude-A-r0"), cell(f"{t}-claude-C-r0")) if x)
        r1x = " ".join(x for x in (cell(f"{t}-codex-A-r0"), cell(f"{t}-codex-C-r0")) if x)
        pad = lambda s, w: s + " " * (w - len(re.sub(r"\x1b\[[0-9;]*m", "", s)))
        print(f"  {TICKET[t]:<10}{pad(r1c, 14)}{pad(r1x, 12)}{pad(cell(f'{t}-claude-A-r90'), 14)}{cell(f'{t}-codex-A-r90')}")
    scores = [attempt(p.parent.name)["mutation"]["score"] for p in sorted((W / "attempts").glob("*-r[09]*/attempt.json"))]
    print(f"\n  {BOLD}all five caught: {sum(s == 1.0 for s in scores)} of {len(scores)} attempts{END}  {DIM}· 1 not scorable{END}")   # cut 4 (third review, 07/12)
    print(f"  {DIM}n/s, not scorable: its only test disagreed with my reference, and the ticket sides with the agent{END}")   # cut 4 (07/12)
    print(f"  {DIM}two results in round 1: the same ticket run again, told to write decision tables before coding{END}")


def oldcode():
    line = next(l for l in (EXP / "bank" / "cobol" / "VALIDATE.cbl").read_text().splitlines() if "TXN-ID = WS-PREV-ID" in l)
    print(f"{DIM}VALIDATE.cbl, the original duplicate check{END}\n")
    print(f"  {YEL}{line.strip()}{END}")
    print(f"  {DIM}compares each line with the line right before it{END}\n")
    for case, label in (("aa", "A, A (twice in a row)"), ("aba", "A, B, A (the ticket)")):
        r = raw(case, "original_code")
        posted = sum(1 for l in r["STMT"] if l[10:22] == "202701300088")
        rej = [l[-2:] for l in r["REJECTS"] if l[:12] == "202701300088"]
        if rej:
            print(f"  {label:<24}{GREEN}debit posted {posted}x · copy rejected with {rej[0]}{END}")
        else:
            print(f"  {label:<24}{RED}debit posted {posted}x · nothing rejected{END}")


def codextest():
    f = W / "attempts" / "T2-codex-A-r90" / "repo" / "tests" / "cases" / "duplicate-resend" / "inbox" / "DAILYTXN.20270130"
    lines = [l.rstrip() for l in f.read_text().splitlines() if l.strip()]
    print(f"{BOLD}Codex's test duplicate-resend{END}  {DIM}(the day's file){END}\n")
    for k, l in enumerate(lines):
        kind = {"D": "debit ", "C": "credit"}.get(l[22], l[22])
        txt = f"{l[0:12]}  {kind} {int(l[23:34]) / 100:>7.2f}"
        mark = {0: f"{YEL}<- first copy{END}", 2: f"{YEL}<- copies side by side{END}",
                3: f"{YEL}<- but line 1 is further up: still found{END}"}.get(k, "")
        print(f"  {k + 1}  {YEL if k in (2, 3) else ''}{txt}{END}   {mark}")
    plan = (W / "attempts" / "T2-codex-A-r90" / "repo" / "TESTING.md").read_text()
    m = re.search(r"Adjacent and additional repeats also receive `07`", plan)
    print(f"\n{DIM}its test plan:{END} \"{m.group(0)}\"")


def oldinput():
    f = EXP / "bank" / "tests" / "cases" / "reject-codes" / "inbox" / "DAILYTXN.20270130"
    lines = [l.rstrip() for l in f.read_text().splitlines() if l.strip()]
    print(f"{BOLD}the old test reject-codes{END}  {DIM}(in the repository before any agent ran){END}\n")
    for k, l in enumerate(lines):
        pair = k > 0 and l[:12] == lines[k - 1][:12] or (k + 1 < len(lines) and l[:12] == lines[k + 1][:12])
        print(f"  {YEL if pair else ''}{l[:12]}  {l[12:22]}  {l[22]}{END}" + (f"   {YEL}<- same ID, right next to it{END}" if pair and l[:12] == lines[k - 1][:12] else ""))


def plans():
    cx = (W / "attempts" / "T2-codex-A-r90" / "repo" / "TESTING.md").read_text()
    cl = (W / "attempts" / "T2-claude-A-r90" / "repo" / "TESTING.md").read_text()
    a = re.search(r"Run all existing cases with their expectations unchanged to guard[^.]*\.", " ".join(cx.split()))
    b = re.search(r"sh tests/run_cases.sh\s+# every case under tests/cases, including the two new ones", cl)
    print(f"{BOLD}Codex, TESTING.md{END}\n  {a.group(0)}\n")
    print(f"{BOLD}Claude Code, TESTING.md{END}\n  {b.group(0)}")


def t4():
    tk = (EXP / "harness" / "tickets" / "T4.md").read_text()
    rule = next(l for l in tk.splitlines() if "Every other conversion keeps truncating" in l).lstrip("- ")
    print(f"{BOLD}BANK-104{END}  {DIM}round conversions into EUR accounts half-even{END}")
    print(f"  {rule}\n")
    sol = (W / "repro-old" / "T4" / "solution" / "cobol" / "EODCLOSE.cbl").read_text().splitlines()
    mut = (W / "repro-old" / "T4" / "mutant" / "cobol" / "EODCLOSE.cbl").read_text().splitlines()
    i = next(k for k, (x, y) in enumerate(zip(sol, mut)) if x != y)
    print(f"{DIM}the mutant, EODCLOSE.cbl (the closing total in BRL){END}")
    print(f"{GREEN}  fix:     {sol[i].strip()}{END}")
    print(f"{RED}  mutant:  {mut[i].strip()} {mut[i + 1].strip()}{END}\n")
    base_cases = {p.name for p in (EXP / "bank" / "tests" / "cases").iterdir()}
    repo_cases = W / "attempts" / "T4-claude-A-r90" / "repo" / "tests" / "cases"
    new = [p for p in sorted(repo_cases.iterdir()) if p.is_dir() and p.name not in base_cases]
    print(f"{BOLD}Claude Code's new tests, on the mutant{END}")
    for l in run_cases(W / "repro-old" / "T4" / "mutant", new):
        print(f"  {GREEN if l.startswith('PASS') else RED}{l}{END}")
    print(f"{BOLD}the old test for currency conversion, on the mutant{END}")
    for l in run_cases(W / "repro-old" / "T4" / "mutant", [EXP / "bank" / "tests" / "cases" / "conversion-truncates"]):
        print(f"  {RED if l.startswith('FAIL') else GREEN}{l.split(':')[0]}{END}")


def cost():
    L = [json.loads(l) for l in (EXP / "ledger.jsonl").read_text().splitlines() if l.strip()]
    secs = [json.loads(p.read_text())["run"]["secs"] for p in sorted((W / "attempts").glob("*-r[09]*/attempt.json"))]
    tot = sum(e["usd"] for e in L)
    runs = [e for e in L if not e["id"].startswith("setup/")]
    setup = tot - sum(e["usd"] for e in runs)
    print(f"{BOLD}time and money{END}  {DIM}both rounds{END}\n")
    print(f"  time per attempt        {min(secs) / 60:.1f} to {max(secs) / 60:.1f} min   ({len(secs)} attempts)")
    print(f"  Claude Code             US$ {sum(e['usd'] for e in runs) / len(runs):.2f} per attempt, API prices   ({len(runs)} attempts)")
    print(f"  Codex                   subscription, not metered per attempt")
    print(f"\n  {BOLD}Claude Code, whole experiment: US$ {tot:.2f}{END}  {DIM}(incl. a US$ {setup:.2f} setup check){END}")


if __name__ == "__main__":
    {"ticket": ticket, "mutaba": mutaba, "twice": twice, "diff": diff, "tests": tests, "oldtest": oldtest, "checks": checks,
     "legacy-prt": legacy_prt, "legacy-eod": legacy_eod, "mutants": mutants, "tally": tally, "oldcode": oldcode, "codextest": codextest,
     "oldinput": oldinput, "plans": plans, "t4": t4, "cost": cost}[sys.argv[1]]()
