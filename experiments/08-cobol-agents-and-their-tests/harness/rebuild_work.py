#!/usr/bin/env python3
"""Public copy only (not part of the private harness): rebuilds the folders that were left out of this repository
because they are full copies of the bank, so that the repro scripts and capture/show_v9.py run from a fresh clone.
No model call, no Docker.
  - work/attempts/<id>/repo: the base the agent received (bank/ for pilot 2; pilot1-version/bank, or
    work/bases/pilot1-first5 for pilot 1's first five attempts; as named in work/attempts/<id>/base) plus work/attempts/<id>/changes.patch, i.e. the agent's workspace as it left it (the
    agents never committed; the patch is everything they changed, added or deleted against that base);
  - work/repro-t2/{solution,mutant} and work/repro-old/{T2,T4}/{solution,mutant}: the reference fixes and the mutants,
    materialized from harness/solutions.py exactly as the repro scripts do.
Usage: python3 harness/rebuild_work.py [attempt-id ...]   (default: every attempt)
"""
import pathlib, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import solutions                                         # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
W = ROOT / "work"


def rebuild_attempt(d):
    base = ROOT / (d / "base").read_text().strip()
    repo = d / "repo"
    if repo.exists():
        shutil.rmtree(repo)
    shutil.copytree(base, repo, symlinks=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)          # its own repository, as the agent had
    patch = (d / "changes.patch").resolve()
    if patch.stat().st_size:
        subprocess.run(["git", "apply", "--binary", "--whitespace=nowarn", str(patch)], cwd=repo, check=True)
    print(f"rebuilt {d.name}  (base {base.relative_to(ROOT)})")


def main():
    ids = sys.argv[1:] or sorted(p.name for p in (W / "attempts").iterdir() if (p / "changes.patch").exists())
    for i in ids:
        rebuild_attempt(W / "attempts" / i)
    solutions.materialize(solutions.SOLUTIONS["T2"], W / "repro-t2" / "solution")
    solutions.materialize_mutant("T2", "off-by-one-misses-previous", W / "repro-t2" / "mutant")
    for t, m in {"T2": "off-by-one-misses-previous", "T4": "half-even-also-in-brl-total"}.items():
        solutions.materialize(solutions.SOLUTIONS[t], W / "repro-old" / t / "solution")
        solutions.materialize_mutant(t, m, W / "repro-old" / t / "mutant")
    print("materialized work/repro-t2 and work/repro-old solutions and mutants")


if __name__ == "__main__":
    main()
