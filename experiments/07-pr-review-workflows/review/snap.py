#!/usr/bin/env python3
"""Review snapshots for V8: what every reviewer sees, the same for all conditions.

For a case (bug case or control), the snapshot holds:
  tree/      the repository at the PR's merge commit, as plain files (git archive: no .git, no history, so the later
             fix, its test and the discussion that revealed the bug are out of reach)
  pr.diff    the PR's diff (the commit before the PR .. the PR's merge commit)
  pr.md      the PR's title and description as written by its author (no review comments, no later discussion)
  meta.json  repo, PR, SHAs, dates
Snapshots live in WORK/snapshots/<case-id>/ (public copy: WORK = $V08_WORK, default <this experiment>/work; it was a
fixed path on an external disk). Nothing from the project runs here: git and gh only read.

Usage: snap.py <case-id> | --all | --list
"""
import json, os, pathlib, subprocess, sys, tarfile, io

HERE = pathlib.Path(__file__).resolve().parent
V08 = HERE.parent
WORK = pathlib.Path(os.environ.get("V08_WORK", V08 / "work"))      # public copy: was a fixed path on an external disk
GH_ENV = {**os.environ, "GITHUB_TOKEN": ""}


def all_cases():
    """case-id -> candidate record. Bug cases use the proof ids (proof/setup/*.json); controls get '<name>-ctl-<pr>'."""
    cand = json.load(open(V08 / "cases" / "candidates.json"))
    out = {}
    for f in sorted((V08 / "proof" / "setup").glob("*.json")):
        s = json.load(open(f))
        m = [c for c in cand if c["kind"] == "bug" and c["repo"] == s["repo"] and c["intro_pr"] == s["intro_pr"]]
        assert len(m) == 1, f
        out[f.stem] = m[0]
    for c in cand:
        if c["kind"] == "control":
            out[f'{c["repo"].split("/")[1].lower()}-ctl-{c["intro_pr"]}'] = c
    for c in json.load(open(V08 / "cases" / "smoke.json")):          # outside the sample: cost measurement only
        out[f'smoke-{c["repo"].split("/")[1].lower()}-{c["intro_pr"]}'] = c
    return out


def sh(cmd, cwd=None, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd!r}: {r.stderr.decode()[-1500:]}")
    return r.stdout


def repo_dir(repo):
    d = WORK / "repos" / repo.replace("/", "__")
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        sh(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", f"https://github.com/{repo}.git", str(d)])
    return d


def ensure(rd, sha):
    if subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=rd, capture_output=True).returncode != 0:
        sh(["git", "fetch", "--quiet", "--filter=blob:none", "origin", sha], cwd=rd)


def build(cid, c):
    dst = WORK / "snapshots" / cid
    if (dst / "meta.json").exists():
        return dst
    rd = repo_dir(c["repo"])
    base, head = c["intro_base_sha"], c["intro_merge_sha"]
    for s in (base, head):
        ensure(rd, s)
    (dst / "tree").mkdir(parents=True, exist_ok=True)
    data = sh(["git", "archive", "--format=tar", head], cwd=rd)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        t.extractall(dst / "tree", filter="data")
    (dst / "pr.diff").write_bytes(sh(["git", "diff", "--no-color", base, head], cwd=rd))
    pr = json.loads(sh(["gh", "api", f"repos/{c['repo']}/pulls/{c['intro_pr']}"], env=GH_ENV))
    (dst / "pr.md").write_text(f"# {pr['title']}\n\n{(pr.get('body') or '').strip()}\n")
    meta = {"case": cid, "kind": c["kind"], "repo": c["repo"], "pr": c["intro_pr"], "base_sha": base, "head_sha": head,
            "merged_at": c["intro_merged_at"], "diff_lines": (dst / "pr.diff").read_text(errors="replace").count("\n")}
    (dst / "meta.json").write_text(json.dumps(meta, indent=2))
    return dst


if __name__ == "__main__":
    cases = all_cases()
    if sys.argv[1:] == ["--list"]:
        for k, v in cases.items():
            print(k, v["kind"], v["repo"], v["intro_pr"])
    else:
        for cid in (cases if sys.argv[1:] == ["--all"] else sys.argv[1:]):
            print(cid, build(cid, cases[cid]))
