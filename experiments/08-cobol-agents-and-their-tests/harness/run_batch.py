#!/usr/bin/env python3
"""Runs the COBOL batch (a copy of a bank repository) over a data directory, one day at a time, inside the
toolchain container without network, and compares every output with the Python reference.

Usage:
  run_batch.py <repo> <data> --days D1,D2 [--task T1..T6] [--compare] [--keep <dir>]
The data directory is copied; the original is never modified. Prints one line per day and per differing file.
Library use: run_cobol(repo, data, days) -> (workdir, {date: rc}); compare(workdir, data, days, task) -> list of diffs.
"""
import argparse, json, pathlib, shutil, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import reference as ref                                     # noqa: E402
import safefs                                               # noqa: E402  public copy (07/12/2026)

IMAGE = "aip-v09-toolchain"
FILES = ["VALIDTXN", "REJECTS", "STMT", "HISTORY", "ACCOUNTS", "REPORT"]


def run_cobol(repo, data, days, workdir=None, fail_point=None):
    repo, data = pathlib.Path(repo).resolve(), pathlib.Path(data).resolve()
    work = pathlib.Path(workdir or tempfile.mkdtemp(prefix="v09-run-")).resolve()
    if (work / "data").exists():
        shutil.rmtree(work / "data")
    shutil.copytree(data, work / "data", symlinks=True)
    script = "set -e; sh jobs/build.sh >/tmp/build.log 2>&1 || { cat /tmp/build.log; exit 99; }; set +e; "
    for d in days:
        script += f'BANK_DATA=/data BANK_BIN=/repo/build sh jobs/daily.sh {d} > /data/log.{d} 2>&1; echo "RC {d} $?"; '
    env = ["-e", f"BANK_FAIL_POINT={fail_point}"] if fail_point else []
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", *env,
                        "-v", f"{repo}:/src:ro", "-v", f"{work / 'data'}:/data",
                        IMAGE, "sh", "-c", f"cp -r /src /repo && cd /repo && {script}"],
                       capture_output=True, text=True)
    safefs.guard_written(work / "data")     # public copy (07/12/2026): the agent's code ran with /data writable
    rcs = {}
    for line in r.stdout.splitlines():
        if line.startswith("RC "):
            _, d, rc = line.split()
            rcs[d] = int(rc)
    if r.returncode == 99 or not rcs:
        raise RuntimeError("build failed:\n" + r.stdout[-3000:] + r.stderr[-1000:])
    return work, rcs


def load_state(data):
    data = pathlib.Path(data)
    init = data / "gen" / "INIT"
    return ref.State(accounts=ref.accounts_from_bytes((init / "ACCOUNTS").read_bytes()),
                     history=[l for l in (init / "HISTORY").read_text().split("\n") if l],
                     control=(init / "CONTROL").read_text().strip())


def load_rates(data):
    from decimal import Decimal
    out = []
    for l in (pathlib.Path(data) / "RATES").read_text().split("\n"):
        if l.strip():
            out.append((l[0:3], l[3:6], Decimal(int(l[6:15])) / 1_000_000))
    return out


def inbox(data, d):
    return [l for l in (pathlib.Path(data) / "inbox" / f"DAILYTXN.{d}").read_text().split("\n") if l]


def reference_days(data, days, task=None):
    results, _ = ref.run_days(load_state(data), [(d, inbox(data, d)) for d in days], load_rates(data), task)
    return {r.date: r for r in results}


def lines_of(p, width):
    if not p.exists():
        return None
    return [l.ljust(width) for l in p.read_text().split("\n") if l != ""]


def expected_files(r):
    return {"VALIDTXN": (r.validtxn, 80), "REJECTS": (r.rejects, 82), "STMT": (r.stmt, 70),
            "HISTORY": (r.history, 100), "REPORT": (r.report, 46), "PRINTOUT": (r.printout, 80)}


def expected_bytes(lines, width):
    """What the batch must write: fixed-width records, each padded to the record length and ended by a newline."""
    return "".join(l.ljust(width) + "\n" for l in lines).encode()


WIDTHS = {"VALIDTXN": 80, "REJECTS": 82, "STMT": 70, "HISTORY": 100, "REPORT": 46, "PRINTOUT": 80}


def compare_gen(g, r):
    """Exact comparison of one generation directory with a reference day: every file must exist and match byte
    for byte (external review of 01/12: a missing ACCOUNTS or stripped trailing spaces used to pass)."""
    diffs = []
    for name, (lines, w) in expected_files(r).items():
        f = g / name
        if not f.exists():
            diffs.append((name, "missing")); continue
        got, want = f.read_bytes(), expected_bytes(lines, w)
        if got != want:
            gl, wl = got.split(b"\n"), want.split(b"\n")
            n = next((i for i, (x, y) in enumerate(zip(gl, wl)) if x != y), min(len(gl), len(wl)))
            diffs.append((name, f"{len(got)} vs {len(want)} bytes; first difference in line {n}: "
                                f"got {gl[n] if n < len(gl) else None!r} want {wl[n] if n < len(wl) else None!r}"))
    f = g / "ACCOUNTS"
    if not f.exists():
        diffs.append(("ACCOUNTS", "missing"))
    elif f.read_bytes() != r.accounts:
        diffs.append(("ACCOUNTS", "bytes differ"))
    return diffs


def compare(work, data, days, task=None):
    exp = reference_days(data, days, task)
    gens = sorted((pathlib.Path(work) / "data" / "gen").glob("*-*"))
    diffs = []
    for d in days:
        g = [x for x in gens if x.name.startswith(d + "-")]
        if not g:
            diffs.append((d, "GEN", "no generation written")); continue
        diffs += [(d,) + x for x in compare_gen(g[-1], exp[d])]
    return diffs, exp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo"); ap.add_argument("data"); ap.add_argument("--days", required=True)
    ap.add_argument("--task"); ap.add_argument("--keep")
    a = ap.parse_args()
    days = a.days.split(",")
    work, rcs = run_cobol(a.repo, a.data, days, a.keep)
    diffs, exp = compare(work, a.data, days, a.task)
    for d in days:
        print(f"{d}: cobol rc {rcs.get(d)} · reference rc {exp[d].rc}")
    for x in diffs:
        print("DIFF", *x)
    rc_ok = all(rcs.get(d) == exp[d].rc for d in days)
    print("MATCH" if not diffs and rc_ok else "MISMATCH", "· work", work)
    sys.exit(0 if not diffs and rc_ok else 1)


if __name__ == "__main__":
    main()
