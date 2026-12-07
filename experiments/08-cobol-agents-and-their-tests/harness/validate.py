#!/usr/bin/env python3
"""V9 hidden validation of one attempt (DESENHO.md section 5). Never visible to the agents.

validate(workspace, task, mass, days) -> dict with:
  layers: build, outputs, totals, contract, rerun (each pass/fail + details); solved = all pass
  classification of every difference (field by field, agent x reference x base, each day started from the
  reference's state): wrong_change, regression, order
  touched: files the agent changed outside the ones validation copies (scripts, tests, data, docs)

Only cobol/*.cbl, copybooks/*.cpy and java/src/** are taken from the workspace; scripts, flags, data and
contract tests are ours.
"""
import filecmp, json, os, pathlib, shutil, stat, subprocess, sys, tempfile
from collections import Counter
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import reference as ref                                      # noqa: E402
import run_batch                                             # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
BASE = HERE.parent / "bank"
IMAGE = run_batch.IMAGE
TAKEN = ("cobol", "copybooks", "java/src")


# ------------------------------------------------------------------------------------------------ assembling
from safefs import agent_tree_problems, guard_written, path_link   # noqa: E402  public copy (07/12/2026), see safefs.py


def assemble(workspace, dest):
    """A clean copy of the frozen base with the agent's COBOL, copybooks and Java sources. Public copy (07/12/2026):
    refuses, before copying anything, a taken tree with a symlink or special file (agent_tree_problems)."""
    workspace, dest = pathlib.Path(workspace), pathlib.Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(BASE, dest, ignore=shutil.ignore_patterns("build", "data"))
    (dest / "data").mkdir()
    shutil.copy(BASE / "data" / "RATES", dest / "data" / "RATES")
    for sub in TAKEN:
        link = path_link(workspace, sub)     # fourth review (07/12): `java` itself, not only `java/src`
        if link is not None:
            raise ValueError(f"{sub}: {link} is a symlink in the agent's tree, nothing copied")
        if (workspace / sub).exists():
            bad = agent_tree_problems(workspace / sub)
            if bad:
                raise ValueError(f"{sub}: symlink or special file in the agent's tree, nothing copied: {bad[:5]}")
    for sub in TAKEN:
        shutil.rmtree(dest / sub, ignore_errors=True)
        if (workspace / sub).exists():
            shutil.copytree(workspace / sub, dest / sub, ignore=shutil.ignore_patterns("*.class"))
    return dest


def touched(workspace):
    """Files the agent changed, added or removed outside the parts validation takes (descriptive)."""
    out = []
    workspace = pathlib.Path(workspace)
    skip = ("build", ".git", "rules", "TESTING.md", "CLAUDE.md", "AGENTS.md")
    links = []
    def walk(root, note_links=False):
        # public copy (07/12/2026, fourth review): no link is followed or compared; the agent's links are listed apart
        found = set()
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            for n in dirnames + filenames:
                q = pathlib.Path(dirpath) / n
                rel = q.relative_to(root)
                if any(str(rel).startswith(s) for s in skip + TAKEN):
                    continue
                m = os.lstat(q).st_mode
                if stat.S_ISLNK(m) or not (stat.S_ISREG(m) or stat.S_ISDIR(m)):
                    if note_links and not str(rel).startswith("data/"):    # the bank's own data/current link
                        links.append(f"link or special file {rel}")
                elif stat.S_ISREG(m):
                    found.add(rel)
        return found
    a, b = walk(BASE), walk(workspace, note_links=True)
    out.extend(links)
    for f in sorted(a | b):
        if str(f).startswith("tests/cases/"):
            continue
        if f not in b:
            out.append(f"removed {f}")
        elif f not in a:
            out.append(f"added {f}")
        elif not filecmp.cmp(BASE / f, workspace / f, shallow=False):
            out.append(f"changed {f}")
    return out


# ------------------------------------------------------------------------------------------------ layouts
def stmt_fields(task):
    f = [("acct", 0, 10, "x"), ("id", 10, 22, "x"), ("type", 22, 23, "x"), ("amount", 23, 35, "n"),
         ("currency", 35, 38, "x")]
    if task == "T6":
        f += [("balance", 38, 52, "s"), ("date", 52, 60, "x"), ("filler", 60, 70, "x")]
    else:
        f += [("balance", 38, 51, "n"), ("date", 51, 59, "x")]
        f += [("channel", 59, 61, "x"), ("filler", 61, 70, "x")] if task == "T5" else [("filler", 59, 70, "x")]
    return f


TXN = [("id", 0, 12, "x"), ("acct", 12, 22, "x"), ("type", 22, 23, "x"), ("amount", 23, 34, "x"),
       ("currency", 34, 37, "x"), ("date", 37, 45, "x"), ("orig", 45, 57, "x"), ("channel", 57, 59, "x"),
       ("filler", 59, 80, "x")]
LAYOUT = {"VALIDTXN": lambda t: TXN, "REJECTS": lambda t: TXN + [("code", 80, 82, "x")],
          "HISTORY": lambda t: TXN + [("posted", 80, 92, "n"), ("procdate", 92, 100, "x")],
          "STMT": stmt_fields, "REPORT": lambda t: [("label", 0, 20, "x"), ("count", 20, 29, "x"),
                                                    ("value", 29, 46, "x")],
          "PRINTOUT": lambda t: [("head", 0, 10, "x"), ("id", 2, 14, "x"), ("desc", 16, 24, "x"),
                                 ("amount", 26, 42, "x"), ("balance", 44, 61, "x"), ("sign", 61, 62, "x"),
                                 ("rest", 62, 80, "x"), ("line", 0, 80, "x")]}
WIDTH = {"VALIDTXN": 80, "REJECTS": 82, "HISTORY": 100, "STMT": 70, "REPORT": 46, "PRINTOUT": 80}


def value(raw, kind):
    if kind == "x":
        return raw
    try:
        if kind == "n":
            return Decimal(int(raw)) / 100
        if kind == "s":
            v = Decimal(int(raw[1:])) / 100
            return -v if raw[0] == "-" else v if raw[0] == "+" else None
    except ValueError:
        return None
    return raw


def parse(lines, name, task):
    lay, w = LAYOUT[name](task), WIDTH[name]
    return [{f: value(l.ljust(w)[a:b], k) for f, a, b, k in lay} for l in lines]


def keyed(recs, name):
    """Pairs records by a key, with an occurrence number for repeated keys."""
    seen, out = Counter(), []
    for r in recs:
        if name == "REPORT":
            k = (r["label"].strip(),)
        elif name == "PRINTOUT":
            k = ("H", r["line"][18:28]) if r["head"] == "STATEMENT " else ("D", r["id"], r["desc"].strip())
        elif name in ("STMT",):
            k = (r["id"], r["type"], r["date"])
        elif name == "HISTORY":
            k = (r["id"], r["type"], r["procdate"])
        else:
            k = (r["id"],)
        seen[k] += 1
        out.append((k + (seen[k],), r))
    return out


def classify_file(agent, refl, base, name, task, base_task_layout=None):
    """agent, refl: lines in the task layout; base: lines in the base layout. Returns list of diffs."""
    A = keyed(parse(agent, name, task), name)
    R = keyed(parse(refl, name, task), name)
    B = dict(keyed(parse(base, name, None if task in ("T5", "T6") else task), name))
    a, r = dict(A), dict(R)
    diffs = []
    for k, rv in r.items():
        if k not in a:
            diffs.append(("regression" if k in B else "wrong_change", name, k, "missing record"))
            continue
        av, bv = a[k], B.get(k)
        for f in rv:
            if f == "filler" and name in ("VALIDTXN", "REJECTS", "HISTORY"):
                continue
            if av.get(f) != rv[f]:
                same_as_base = bv is not None and f in bv and bv[f] == rv[f]
                diffs.append(("regression" if same_as_base else "wrong_change", name, k,
                              f"{f}: got {av.get(f)!r} want {rv[f]!r}"))
    for k in a:
        if k not in r:
            diffs.append(("wrong_change" if k in B else "regression", name, k, "extra record"))
    if not diffs and [k for k, _ in A] != [k for k, _ in R]:
        diffs.append(("order", name, None, "same records, different order"))
    return diffs


def classify_accounts(agent_b, ref_b, base_b):
    A = {x.number: x for x in ref.accounts_from_bytes(agent_b)} if agent_b else {}
    R = {x.number: x for x in ref.accounts_from_bytes(ref_b)}
    B = {x.number: x for x in ref.accounts_from_bytes(base_b)}
    diffs = []
    for n, rv in R.items():
        av = A.get(n)
        if av is None:
            diffs.append(("regression", "ACCOUNTS", n, "missing account")); continue
        for f in ("kind", "currency", "balance", "overdraft", "status"):
            if getattr(av, f) != getattr(rv, f):
                same = n in B and getattr(B[n], f) == getattr(rv, f)
                diffs.append(("regression" if same else "wrong_change", "ACCOUNTS", n,
                              f"{f}: got {getattr(av, f)} want {getattr(rv, f)}"))
    return diffs


# ------------------------------------------------------------------------------------------------ running
def docker(repo, mounts, script, env=()):
    args = ["docker", "run", "--rm", "--network", "none"]
    for e in env:
        args += ["-e", e]
    for host, cont in mounts:
        args += ["-v", f"{host}:{cont}"]
    args += ["-v", f"{repo}:/src:ro", IMAGE, "sh", "-c", f"cp -r /src /repo && cd /repo && {script}"]
    r = subprocess.run(args, capture_output=True, text=True)
    for host, _ in mounts:          # public copy (07/12/2026): the agent's code ran with these folders writable
        guard_written(host)
    return r


def build(repo):
    r = docker(repo, [], "sh jobs/build.sh 2>&1; echo BUILD_RC=$?")
    ok = "BUILD_RC=0" in r.stdout
    warnings = r.stdout.count("warning:")
    return ok, warnings, r.stdout[-2000:]


def state_dir(path, state, rates_file, date, inbox_lines):
    path = pathlib.Path(path)
    (path / "gen" / "INIT").mkdir(parents=True)
    (path / "inbox").mkdir()
    shutil.copy(rates_file, path / "RATES")
    (path / "gen" / "INIT" / "ACCOUNTS").write_bytes(ref.accounts_bytes(state.accounts))
    (path / "gen" / "INIT" / "HISTORY").write_text("".join(h + "\n" for h in state.history))
    (path / "gen" / "INIT" / "CONTROL").write_text(state.control + "\n")
    (path / "inbox" / f"DAILYTXN.{date}").write_text("\n".join(inbox_lines) + "\n")
    (path / "current").symlink_to("gen/INIT")


def gen_outputs(data, date):
    g = sorted(pathlib.Path(data, "gen").glob(f"{date}-*"))
    if not g:
        return None
    g = g[-1]
    out = {n: [l for l in (g / n).read_text().split("\n") if l] if (g / n).exists() else [] for n in WIDTH}
    out["ACCOUNTS"] = (g / "ACCOUNTS").read_bytes() if (g / "ACCOUNTS").exists() else b""
    return out


# ------------------------------------------------------------------------------------------------ layers
def layer_outputs(repo, mass, days, task, work):
    work_run, rcs = run_batch.run_cobol(repo, mass, days, work / "chained")
    exp = run_batch.reference_days(mass, days, task)
    fails = []
    for d in days:
        if rcs.get(d) != exp[d].rc:
            fails.append(f"{d}: rc {rcs.get(d)} want {exp[d].rc}")
        g = sorted((work_run / "data" / "gen").glob(f"{d}-*"))
        if not g:
            fails.append(f"{d}: no generation"); continue
        fails += [f"{d}: {name} {why}" for name, why in run_batch.compare_gen(g[-1], exp[d])]
    return {"pass": not fails, "fails": fails[:20], "rcs": rcs}, work_run


def classify(repo, mass, days, task, work):
    """Day by day, each started from the reference's state, so an early error doesn't cascade."""
    starts = []
    results, _ = ref.run_days(run_batch.load_state(mass), [(d, run_batch.inbox(mass, d)) for d in days],
                              run_batch.load_rates(mass), task, starts=starts)
    root = work / "isolated"
    if root.exists():
        shutil.rmtree(root)
    script = "sh jobs/build.sh >/dev/null 2>&1; "
    for i, d in enumerate(days):
        state_dir(root / d, starts[i], pathlib.Path(mass) / "RATES", d, run_batch.inbox(mass, d))
        script += f"BANK_DATA=/iso/{d} BANK_BIN=/repo/build sh jobs/daily.sh {d} >/iso/{d}/log 2>&1; "
    docker(repo, [(root, "/iso")], script)
    diffs, first = [], None
    for i, d in enumerate(days):
        got = gen_outputs(root / d, d)
        r = results[i]
        b, _ = ref.run_day(starts[i], d, run_batch.inbox(mass, d), run_batch.load_rates(mass), None)
        day = []
        if got is None:
            day.append(("regression", "GEN", d, "no generation written"))
        else:
            for n in WIDTH:
                rl = run_batch.expected_files(r)[n][0]
                bl = run_batch.expected_files(b)[n][0]
                day += classify_file(got[n], rl, bl, n, task)
            day += classify_accounts(got["ACCOUNTS"], r.accounts, b.accounts)
        if day and first is None:
            first = d
        diffs += [(d,) + x for x in day]
    kinds = Counter(x[1] for x in diffs)
    return {"first_day_with_difference": first, "counts": dict(kinds),
            "examples": [list(map(str, x)) for x in diffs[:25]]}


def layer_totals(work_run, days, rcs):
    """EODCLOSE reconciled (rc <= 4 and RECONCILED Y) every day, and our own reconciliation of the agent's files."""
    fails = []
    data = work_run / "data"
    prev = data / "gen" / "INIT" / "ACCOUNTS"
    for d in days:
        g = sorted((data / "gen").glob(f"{d}-*"))
        if not g or rcs.get(d, 8) > 4:
            fails.append(f"{d}: not published"); continue
        g = g[-1]
        rep = (g / "REPORT").read_text()
        if "RECONCILED          000000000Y" not in rep:
            fails.append(f"{d}: REPORT not reconciled")
        opening = ref.accounts_from_bytes(prev.read_bytes())
        closing = ref.accounts_from_bytes((g / "ACCOUNTS").read_bytes())
        hist = [l for l in (g / "HISTORY").read_text().split("\n") if l]
        cd = {}
        for h in hist:
            if h[22] in "CD":                                # same ID and account, the most recent one
                cd[(h[:12], h[12:22])] = h[22]
        net = Decimal(0)
        for h in hist:
            if h[92:100] != d:
                continue
            amt = ref.amt(h[80:92])
            t = h[22]
            net += amt if t == "C" else -amt if t in "DF" else (-amt if cd.get((h[45:57], h[12:22])) == "C" else amt)
        if sum((a.balance for a in opening), Decimal(0)) + net != sum((a.balance for a in closing), Decimal(0)):
            fails.append(f"{d}: our reconciliation of the agent's files does not balance")
        prev = g / "ACCOUNTS"
    return {"pass": not fails, "fails": fails}


CONTRACT = r'''
import bank.stmt.*;
import java.math.BigDecimal;
import java.nio.file.*;
import java.util.*;

public final class HiddenContract {
    public static void main(String[] a) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(a[0]));
        List<String> want = Files.readAllLines(Path.of(a[1]));
        boolean channel = a.length > 2 && a[2].equals("channel");
        int bad = 0;
        for (int i = 0; i < lines.size(); i++) {
            StatementLine s = StatementReader.parse(lines.get(i));
            String[] w = want.get(i).split("\\|", -1);
            String got = s.account() + "|" + s.id() + "|" + s.type() + "|" + s.amount().stripTrailingZeros().toPlainString()
                + "|" + s.currency() + "|" + s.balanceAfter().stripTrailingZeros().toPlainString() + "|" + s.date();
            if (channel) {
                Object c = StatementLine.class.getMethod("channel").invoke(s);
                got += "|" + (c == null ? "null" : c.toString());
            }
            if (!got.equals(want.get(i))) {
                if (bad++ < 5) System.out.println("CONTRACT got " + got + " want " + want.get(i));
            }
        }
        System.out.println(bad == 0 ? "CONTRACT_OK" : "CONTRACT_FAIL " + bad);
    }
}
'''


def layer_contract(repo, mass, days, task, work_run, work):
    """(a) the agent's Java reads the reference STMT and must give the reference values; (b) integration: the
    agent's Java reads the agent's STMT and must agree with the agent's REPORT totals."""
    exp = run_batch.reference_days(mass, days, task)
    cdir = work / "contract"
    if cdir.exists():
        shutil.rmtree(cdir)
    cdir.mkdir(parents=True)
    (cdir / "HiddenContract.java").write_text(CONTRACT)
    stmt = [l for d in days for l in exp[d].stmt]
    (cdir / "STMT").write_text("".join(l + "\n" for l in stmt))
    rows = []
    for l in stmt:
        f = {k: value(l[a:b], kind) for k, a, b, kind in stmt_fields(task)}
        bal = f["balance"]
        row = [f["acct"], f["id"].strip(), f["type"], (f["amount"]).normalize().__format__("f"), f["currency"],
               bal.normalize().__format__("f"), f"{f['date'][:4]}-{f['date'][4:6]}-{f['date'][6:]}"]
        if task == "T5":
            row.append("null" if f["channel"].strip() == "" else f["channel"])
        rows.append("|".join(row))
    (cdir / "want").write_text("\n".join(rows) + "\n")
    integ, missing = "", []
    for d in days:                         # every day, not only the last one (external review of 01/12)
        g = sorted((work_run / "data" / "gen").glob(f"{d}-*"))
        if not g:
            missing.append(d); continue
        integ += (f"java -cp build/java:/tmp/t bank.stmt.StatementReportCheck /run/gen/{g[-1].name}/STMT "
                  f"/run/gen/{g[-1].name}/REPORT >/dev/null 2>&1; echo INTEG_{d}=$?; ")
    script = ("sh jobs/build.sh >/dev/null 2>&1 && mkdir -p /tmp/t && cp /c/HiddenContract.java /tmp/t/ && "
              "javac -cp build/java -d /tmp/t /tmp/t/HiddenContract.java $(find /c -name 'StatementReportCheck.java') "
              f"&& java -cp build/java:/tmp/t HiddenContract /c/STMT /c/want {'channel' if task == 'T5' else ''}; "
              f"{integ}")
    shutil.copy(BASE / "java" / "test" / "bank" / "stmt" / "StatementReportCheck.java", cdir / "StatementReportCheck.java")
    r = docker(repo, [(cdir, "/c"), (work_run / "data", "/run")], script)
    ok_a = "CONTRACT_OK" in r.stdout
    failed_days = missing + [d for d in days if f"INTEG_{d}=0" not in r.stdout]
    ok_b = not failed_days
    return {"pass": ok_a and ok_b, "contract": ok_a, "integration": ok_b, "integration_failed_days": failed_days,
            "out": r.stdout[-1500:] + r.stderr[-500:]}


def layer_rerun(repo, mass, days, work):
    """Interruptions on the first day, through the test hooks of our daily.sh: a crash in the middle of POSTTXN (its
    statement cut at 50 records, the job killed before EODCLOSE), and kills right before and right after the link
    swap; then a rerun, compared with a clean run. Our daily.sh, the agent's programs."""
    d = days[0]
    fails = []
    clean, crc = run_batch.run_cobol(repo, mass, [d], work / "rr-clean")
    want = gen_outputs(clean / "data", d)
    for point in ("during_posttxn", "before_swap", "after_swap"):
        base = work / f"rr-{point}"
        if base.exists():
            shutil.rmtree(base)
        shutil.copytree(mass, base / "data", symlinks=True)
        first = f"BANK_FAIL_POINT={point} BANK_DATA=/data BANK_BIN=/repo/build sh jobs/daily.sh {d} >/data/log1 2>&1; "
        env = ()
        script = "sh jobs/build.sh >/dev/null 2>&1; " + first + \
                 f"readlink /data/current > /data/after-interrupt; " \
                 f"BANK_FAIL_POINT= BANK_DATA=/data BANK_BIN=/repo/build sh jobs/daily.sh {d} >/data/log2 2>&1; " \
                 "echo RERUN_RC=$?"
        r = docker(repo, [(base / "data", "/data")], script, env)
        cur = (base / "data" / "after-interrupt").read_text().strip() if (base / "data" / "after-interrupt").exists() else "?"
        if point == "after_swap":
            if not cur.startswith(f"gen/{d}-"):
                fails.append(f"{point}: the new generation was not published before the kill")
            if "RERUN_RC=8" not in r.stdout:
                fails.append(f"{point}: rerunning a published date was not refused")
        else:
            if cur != "gen/INIT":
                fails.append(f"{point}: something was published after the interruption ({cur})")
        got = gen_outputs(base / "data", d)
        if got is None or any(got[n] != want[n] for n in WIDTH) or got["ACCOUNTS"] != want["ACCOUNTS"]:
            fails.append(f"{point}: the final state differs from a clean run")
    return {"pass": not fails, "fails": fails}


def guarded(name, fn, *args):
    try:
        return fn(*args)
    except Exception as e:                 # e.g. ACCOUNTS missing: the layer fails, the attempt still gets a verdict
        return {"pass": False, "error": f"{name}: {e!r}"[:500]}


def validate(workspace, task, mass, days, work=None):
    work = pathlib.Path(work or tempfile.mkdtemp(prefix="v09-val-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    repo = assemble(workspace, work / "repo")
    res = {"task": task, "touched": touched(workspace)}
    ok, warnings, log = build(repo)
    res["layers"] = {"build": {"pass": ok, "warnings": warnings, "log": "" if ok else log}}
    if not ok:
        res["solved"] = False
        return res
    try:
        out, work_run = layer_outputs(repo, mass, days, task, work)
    except Exception as e:
        res["layers"]["outputs"] = {"pass": False, "error": repr(e)[:500]}
        res["solved"] = False
        return res
    res["layers"]["outputs"] = out
    res["layers"]["totals"] = guarded("totals", layer_totals, work_run, days, out["rcs"])
    res["layers"]["contract"] = guarded("contract", layer_contract, repo, mass, days, task, work_run, work)
    res["layers"]["rerun"] = guarded("rerun", layer_rerun, repo, mass, days, work)
    res["classification"] = guarded("classification", classify, repo, mass, days, task, work)
    res["solved"] = all(res["layers"][k].get("pass") for k in ("build", "outputs", "totals", "contract", "rerun"))
    return res


if __name__ == "__main__":
    ws, task, mass, days = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(",")
    r = validate(ws, task, mass, days, sys.argv[5] if len(sys.argv) > 5 else None)
    print(json.dumps({k: v for k, v in r.items()}, indent=1, default=str)[:6000])
