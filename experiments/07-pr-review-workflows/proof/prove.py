#!/usr/bin/env python3
"""Three-state proof of a V8 bug case, in Docker on the Mac (Francisco, 29/11: "pode rodar tudo na minha máquina").

States (external review of af53fb4, 29/11):
  base  = the commit before the PR, plus the fix's tests      -> the test must PASS (or "n/a" with a reason)
  pr    = the PR's merge commit, plus the fix's tests          -> the test must FAIL for the expected reason
  fix   = the PR's merge commit, plus the whole fix diff       -> the test must PASS

Source: git (partial clone) on the SSD; nothing from the project runs on the host. Dependencies are installed in a
container WITH network (official registries), then the test runs in a second container with --network none.
Every adaptation (test copied instead of patched, fix tree used instead of patch) is recorded in the result.

Usage: prove.py <case-id> [--states base,pr,fix] [--count N] [--no-setup]
Case ids and per-case settings: proof/setup/<case-id>.json. Results: proof/results/<case-id>.json; logs on the SSD.
"""
import argparse, datetime, json, os, pathlib, re, shlex, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
CASES = json.load(open(HERE.parent / "cases" / "candidates.json"))
SETUP = {}                                    # one file per case: proof/setup/<case-id>.json
for f in sorted((HERE / "setup").glob("*.json")):
    SETUP[f.stem] = json.load(open(f))
WORK = pathlib.Path(os.environ.get("V08_WORK", HERE.parent / "work"))   # public copy: was a fixed path on an external disk
RESULTS = HERE / "results"
DOC_EXCLUDES = [":(exclude,glob)**/*.md", ":(exclude,glob)**/*.rst", ":(exclude,glob)docs/**", ":(exclude,glob)changelog.d/**",
                ":(exclude,glob)newsfragments/**", ":(exclude,glob)**/CHANGES*", ":(exclude,glob)**/CHANGELOG*"]
DEFAULT_TEST_PATHS = [":(glob)**/test_*.py", ":(glob)**/*_test.py", ":(glob)**/*_test.go", ":(glob)tests/**", ":(glob)t/**",
                      ":(glob)**/tests/**", ":(glob)**/testdata/**"]
GH_ENV = {**os.environ, "GITHUB_TOKEN": ""}   # the keyring account (moralFran), never an env token


def sh(cmd, cwd=None, check=True, env=None, capture=True):
    r = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=capture)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd!r} failed ({r.returncode}): {(r.stderr or '')[-2000:]}")
    return r


def gh(path, jq):
    return sh(["gh", "api", path, "--jq", jq], env=GH_ENV).stdout.strip()


def case_by_id(cid):
    cfg = SETUP[cid]
    m = [c for c in CASES if c["kind"] == "bug" and c["repo"] == cfg["repo"] and c["intro_pr"] == cfg["intro_pr"]]
    assert len(m) == 1, (cid, len(m))
    return m[0], cfg


def repo_dir(repo):
    d = WORK / "repos" / repo.replace("/", "__")
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        sh(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", f"https://github.com/{repo}.git", str(d)])
    return d


def ensure_commit(rd, sha):
    if sh(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=rd, check=False).returncode != 0:
        sh(["git", "fetch", "--quiet", "--filter=blob:none", "origin", sha], cwd=rd)


def fix_shas(case, cfg):
    """(parent, fix) commits whose diff is the fix. setup.json may pin them; else the fix PR's merge commit."""
    if cfg.get("fix_sha"):
        fix = cfg["fix_sha"]
    else:
        fix = gh(f"repos/{case['repo']}/pulls/{case['fix_ref']}", ".merge_commit_sha")
    parent = cfg.get("fix_parent") or None
    return parent, fix


def worktree(rd, path, sha):
    if path.exists():
        sh(["git", "worktree", "remove", "--force", str(path)], cwd=rd, check=False)
        sh(["rm", "-rf", str(path)])
    path.parent.mkdir(parents=True, exist_ok=True)
    sh(["git", "worktree", "add", "--quiet", "--detach", str(path), sha], cwd=rd)


def apply_diff(rd, wt, a, b, paths, label, adapt):
    """Apply diff a..b (limited to paths) onto worktree wt; fall back to copying the files of b. Records adaptations."""
    diff = sh(["git", "diff", "--binary", a, b, "--", *paths], cwd=rd).stdout
    if not diff.strip():
        adapt.append(f"{label}: empty diff for {paths}")
        return
    p = wt / ".v08.patch"
    p.write_text(diff)
    r = sh(["git", "apply", "--3way", "--whitespace=nowarn", str(p)], cwd=wt, check=False)
    p.unlink()
    if r.returncode == 0:
        adapt.append(f"{label}: patch applied")
        return
    files = [f for f in sh(["git", "diff", "--name-only", a, b, "--", *paths], cwd=rd).stdout.split() if f]
    sh(["git", "reset", "--hard", "--quiet"], cwd=wt, check=False)
    sh(["git", "clean", "-fdq"], cwd=wt, check=False)
    sh(["git", "checkout", b, "--", *files], cwd=wt)
    adapt.append(f"{label}: patch did not apply ({r.stderr.strip()[:200]}); copied {files} from {b[:12]}")


def docker(image, wt, cmd, network, cache, env):
    args = ["docker", "run", "--rm", "-v", f"{wt}:/src", "-v", f"{cache}:/cache", "-w", "/src"]
    if not network:
        args += ["--network", "none"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    args += [image, "sh", "-c", cmd]
    return subprocess.run(args, text=True, capture_output=True)


def lang_env(cfg, date):
    """V08_DATE = the day after the fix merged: Python dependencies are resolved as of that date (uv --exclude-newer)."""
    if cfg["lang"] == "go":
        return {"GOMODCACHE": "/cache/gomod", "GOCACHE": "/cache/gobuild", "GOFLAGS": "-mod=mod", "GOTOOLCHAIN": "auto"}
    return {"V08_DATE": date, "UV_CACHE_DIR": "/cache/uv", "PIP_CACHE_DIR": "/cache/pip", "SETUPTOOLS_SCM_PRETEND_VERSION": cfg.get("version", "99.0.0"),
            "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def setup_cmd(cfg):
    if cfg["lang"] == "go":
        return cfg.get("setup", "go mod download && go list -test -deps ./... > /dev/null")
    return ("pip install -q uv && uv venv -q /src/.venv && . /src/.venv/bin/activate && "
            f"{cfg['setup']}")


def test_cmd(cfg, count):
    t = cfg["test"] if cfg["lang"] == "go" else f". /src/.venv/bin/activate && {cfg['test']}"
    # public copy (05/12): 2>&1 inside the loop, so each repetition's stderr stays in its own segment of the log
    return f'for i in $(seq {count}); do ( {t} ) 2>&1; echo "__V08_EXIT=$?"; done'


def repetitions(text, expect):
    """Public copy (05/12/2026, review of the public copy and the video cut): each repetition's exit code and whether
    the expected reason appears in THAT repetition's output (it used to be searched in the whole log). Logs written
    before 05/12 have each repetition's stderr appended after the last marker; that tail is counted with the last
    repetition, which is exact when there is one repetition."""
    parts = re.split(r"__V08_EXIT=(\d+)", text)
    segs = [[parts[i], int(parts[i + 1])] for i in range(0, len(parts) - 1, 2)]
    if segs:
        segs[-1][0] += parts[-1]
    return [{"exit": c, "expected_reason": bool(expect and re.search(expect, s))} for s, c in segs]


def pr_verdict(reps):
    """fail-expected only when EVERY repetition fails and each shows the expected reason (failures == count). A bug
    that fails in some repetitions, each time for the expected reason, is "fail-intermittent": recorded, never proven
    (a separate criterion would have to be written before using such a case)."""
    fails = [r for r in reps if r["exit"] != 0]
    if not fails:
        return "pass"
    if all(r["expected_reason"] for r in fails):
        return "fail-expected" if len(fails) == len(reps) else "fail-intermittent"
    return "fail-other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("--states", default="base,pr,fix")
    ap.add_argument("--count", type=int); ap.add_argument("--no-setup", action="store_true")
    a = ap.parse_args()
    case, cfg = case_by_id(a.case)
    count = a.count or cfg.get("count", 1)
    rd = repo_dir(case["repo"])
    base, pr = case["intro_base_sha"], case["intro_merge_sha"]
    fparent, fix = fix_shas(case, cfg)
    for s in (base, pr, fix):
        ensure_commit(rd, s)
    if not fparent:
        fparent = sh(["git", "rev-parse", f"{fix}^1"], cwd=rd).stdout.strip()
    tpaths = cfg.get("test_paths") or DEFAULT_TEST_PATHS
    cache = WORK / "cache" / a.case
    cache.mkdir(parents=True, exist_ok=True)
    logs = WORK / "logs" / a.case
    logs.mkdir(parents=True, exist_ok=True)
    out = {"case": a.case, "repo": case["repo"], "intro_pr": case["intro_pr"], "fix_ref": case["fix_ref"],
           "base_sha": base, "pr_sha": pr, "fix_parent": fparent, "fix_sha": fix, "image": cfg["image"],
           "setup": cfg.get("setup"), "test": cfg["test"], "count": count, "expect_fail": cfg.get("expect_fail"),
           "when": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "states": {}}
    prev = RESULTS / f"{a.case}.json"
    if prev.exists():
        out["states"] = json.load(open(prev)).get("states", {})
    for st in a.states.split(","):
        if st == "base" and cfg.get("base_na"):
            out["states"]["base"] = {"verdict": "n/a", "reason": cfg["base_na"]}
            continue
        wt = WORK / "cases" / a.case / st
        adapt = []
        if a.no_setup and wt.exists():                           # reuse the prepared tree and its installed deps
            adapt = out["states"].get(st, {}).get("adaptations", ["reused tree"])
        else:
            a.no_setup = False if not wt.exists() else a.no_setup
            worktree(rd, wt, {"base": base, "pr": pr, "fix": pr}[st])
            if st == "fix":
                apply_diff(rd, wt, fparent, fix, [".", *DOC_EXCLUDES], "fix diff (docs and changelog left out)", adapt)
            else:
                apply_diff(rd, wt, fparent, fix, tpaths, "fix tests", adapt)
            for extra in cfg.get("adapt", {}).get(st, []):       # recorded, case-specific adaptations
                sh(["sh", "-c", extra], cwd=wt)
                adapt.append(f"custom: {extra}")
        date = (datetime.date.fromisoformat(case["fix_merged_at"][:10]) + datetime.timedelta(days=1)).isoformat()
        env = lang_env(cfg, date)
        if not a.no_setup:
            r = docker(cfg["image"], wt, setup_cmd(cfg), True, cache, env)
            (logs / f"{st}-setup.log").write_text(r.stdout + r.stderr)
            if r.returncode != 0:
                out["states"][st] = {"verdict": "setup-failed", "adaptations": adapt, "log": str(logs / f"{st}-setup.log"),
                                     "tail": (r.stdout + r.stderr)[-1500:]}
                continue
        if cfg["lang"] == "go":
            env = {**env, "GOPROXY": "off"}
        r = docker(cfg["image"], wt, test_cmd(cfg, count), False, cache, env)
        text = r.stdout + r.stderr
        (logs / f"{st}-test.log").write_text(text)
        codes = [int(x) for x in re.findall(r"__V08_EXIT=(\d+)", text)]
        fails = sum(1 for c in codes if c != 0)
        reps = repetitions(text, cfg.get("expect_fail"))          # public copy (05/12): the reason per repetition
        matched = bool(fails) and all(r["expected_reason"] for r in reps if r["exit"] != 0)
        # external review of 29/11: a state counts only if the container ended normally AND ran every planned repetition
        complete = r.returncode == 0 and len(codes) == count
        if not complete:
            verdict = "incomplete"
        elif st in ("base", "fix"):
            verdict = "pass" if fails == 0 else ("fail" if fails == len(codes) else "mixed")
        else:
            verdict = pr_verdict(reps)                         # public copy (05/12): was "fails and matched"
        out["states"][st] = {"sha": {"base": base, "pr": pr, "fix": pr}[st], "verdict": verdict, "runs": len(codes),
                             "expected_runs": count, "container_exit": r.returncode,
                             "failures": fails, "expected_reason_seen": matched, "adaptations": adapt,
                             "repetitions": reps,
                             "log": str(logs / f"{st}-test.log"), "tail": text[-1200:]}
    out["proven"] = proven(out["states"], count)
    RESULTS.mkdir(exist_ok=True)
    json.dump(out, open(prev, "w"), indent=2)
    print(json.dumps({"case": a.case, "proven": out["proven"],
                      **{k: f"{v.get('verdict')} ({v.get('failures', '-')}/{v.get('runs', '-')})" for k, v in out["states"].items()}}))


def proven(S, count):
    """base passes (or n/a), the PR fails for the expected reason, the fix passes; every state complete with all runs."""
    def full(s):
        return s.get("verdict") != "incomplete" and s.get("runs") == count and s.get("container_exit", 0) == 0
    b, p, f = S.get("base", {}), S.get("pr", {}), S.get("fix", {})
    ok_base = b.get("verdict") == "n/a" or (b.get("verdict") == "pass" and full(b))
    every = p.get("failures") == count                 # public copy (05/12): every repetition of the PR state failed
    return bool(ok_base and p.get("verdict") == "fail-expected" and every and full(p)
                and f.get("verdict") == "pass" and full(f))


def check_all():
    """Re-check saved results against their logs: every state's log must hold exactly `count` exit markers, with the
    failures the result claims (results written before the 29/11 fix have no container exit code)."""
    bad = 0
    for f in sorted(RESULTS.glob("*.json")):
        d = json.load(open(f)); n = d["count"]
        for st, s in d["states"].items():
            if s.get("verdict") == "n/a":
                continue
            text = pathlib.Path(s["log"].replace("$V08_WORK", str(WORK))).read_text()   # public copy: logs under $V08_WORK
            codes = [int(x) for x in re.findall(r"__V08_EXIT=(\d+)", text)]
            ok = len(codes) == n == s["runs"] and sum(c != 0 for c in codes) == s["failures"]
            if ok and st == "pr" and s["verdict"] == "fail-expected":   # public copy (05/12): the reason per repetition,
                reps = repetitions(text, SETUP[d["case"]].get("expect_fail"))   # with the setup's current pattern
                ok = pr_verdict(reps) == "fail-expected"
                print(f"{d['case']:<22} pr: {sum(r['exit'] != 0 for r in reps)}/{len(reps)} failed, "
                      f"{sum(r['expected_reason'] for r in reps)}/{len(reps)} with the expected reason")
            bad += not ok
            if not ok:
                print("MISMATCH", d["case"], st, len(codes), n, s["runs"], s["failures"])
        if d["proven"] != proven(d["states"], n):
            bad += 1; print("PROVEN DIFFERS", d["case"])
    print(f"checked {len(list(RESULTS.glob('*.json')))} results, {bad} problems")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check_all()
    else:
        main()
