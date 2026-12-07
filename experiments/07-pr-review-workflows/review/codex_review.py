#!/usr/bin/env python3
"""Block 2 of V8: Codex's own review, as shipped (Francisco, 29/11: "codex vamos usar a opção do code review dele mesmo
na cli aqui"). Runs on the Mac with his Codex login (his ChatGPT plan, outside the US$60 of API calls).

For a case: a fresh git repository with the commit before the PR on `main` and the PR's merge-commit tree on branch
`pr`, whose commit message is the PR's title and description (what a reviewer of that PR sees); then
`codex review --base main` with its built-in review prompt and no extra instructions.
Isolation (external review of 29/11: the first runner only set read-only, so files outside the copy, such as the
answer key, were readable, and Codex's memories were on):
  - a separate CODEX_HOME (WORK/codex-home) holding only a config we write: Francisco's model and reasoning effort
    (read from ~/.codex/config.toml, recorded), memories off, and a permission profile "v08" that denies reads
    everywhere except the OS minimum and the workspace (the case's copy), with network off. His AGENTS.md,
    instructions, history and memories are NOT loaded. Login: a symlink to ~/.codex/auth.json (never read or copied).
  - no `sandbox_mode` anywhere (it would override permission profiles), and `--disable memories` on the command.
The only reads allowed outside the copy are the Codex binary (~/.local/bin and ~/.codex/packages/standalone): Codex
runs itself inside the sandbox to load the workspace's AGENTS.md, and without them it fails to start.
Tested on 29/11 with `codex sandbox -P v08`: the copy is readable; candidates.json, ~/.codex/memories and
~/.codex/config.toml are "Operation not permitted"; network fails.

Usage: codex_review.py <case-id> [<case-id> ...] | --sample
Output: WORK/codex/<case>/review.txt (+ stderr log) and review/codex-runs/<case>.json.
"""
import io, json, os, pathlib, re, subprocess, sys, tarfile, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from snap import WORK, all_cases, ensure, repo_dir   # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent


def sh(cmd, cwd=None, **kw):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd!r}: {(r.stderr or b'')[-800:]}")
    return r.stdout


def extract(rd, sha, dst):
    with tarfile.open(fileobj=io.BytesIO(sh(["git", "archive", "--format=tar", sha], cwd=rd))) as t:
        t.extractall(dst, filter="data")


PROFILE = """default_permissions = "v08"

[features]
memories = false

[permissions.v08.filesystem]
":root" = "deny"
":minimal" = "read"
"~/.local/bin" = "read"
"~/.codex/packages/standalone" = "read"

[permissions.v08.filesystem.":workspace_roots"]
"." = "read"

[permissions.v08.network]
enabled = false
"""


def codex_home():
    """WORK/codex-home: our config (his model and effort + the v08 profile) and a symlink to his auth.json."""
    home = WORK / "codex-home"
    home.mkdir(parents=True, exist_ok=True)
    d = codex_defaults()
    (home / "config.toml").write_text(f'model = "{d["model"]}"\nmodel_reasoning_effort = "{d["model_reasoning_effort"]}"\n'
                                      f'approval_policy = "never"\n\n{PROFILE}')
    link = home / "auth.json"
    if not link.is_symlink():
        link.symlink_to(pathlib.Path.home() / ".codex" / "auth.json")
    return home


def dedupe(report):
    """Codex prints each review comment twice in stdout; keep the first copy of each '- [P..]' item, in order."""
    items, seen, out = re.split(r"\n(?=- \[P\d\])", report), set(), []
    for it in items:
        key = it.strip().split("\n")[0]
        if it.strip().startswith("- [P") and key in seen:
            continue
        seen.add(key); out.append(it)
    return "\n".join(out)


def connector_calls(home, repo, since=0.0):
    """Public copy (07/12/2026, check of the archived run): the account connector calls (`tools.mcp__<name>(` in the
    code Codex runs, or a direct `mcp__` call) in the session logs under `home`/sessions whose working directory is
    `repo`, modified after `since`. The permission profile turns the network off for Codex's commands, but a ChatGPT
    connector such as GitHub runs on OpenAI's side: in the archived run, tailscale-21359 used it twice (two files of
    golang/net v0.59.0, a dependency; not Tailscale and not the fix). Empty list = none."""
    calls = []
    for f in sorted(pathlib.Path(home, "sessions").rglob("rollout-*.jsonl")):
        if f.stat().st_mtime < since:
            continue
        cwd, found = None, []
        for line in open(f, errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            p = d.get("payload") or {}
            if d.get("type") == "turn_context" and cwd is None:
                cwd = p.get("cwd")
            if p.get("type") == "custom_tool_call":
                found += re.findall(r"tools\.(mcp__[A-Za-z0-9_]+)\(", p.get("input") or "")
            elif p.get("type") == "function_call" and str(p.get("name", "")).startswith("mcp__"):
                found.append(p["name"])
        if cwd and pathlib.Path(cwd).resolve() == pathlib.Path(repo).resolve():
            calls += found
    return calls


def codex_defaults():
    cfg = (pathlib.Path.home() / ".codex" / "config.toml").read_text()
    get = lambda k: (re.search(rf'^\s*{k}\s*=\s*"([^"]+)"', cfg, re.M) or [None, None])[1]
    return {"model": get("model"), "model_reasoning_effort": get("model_reasoning_effort"),
            "codex_version": sh(["codex", "--version"]).decode().strip()}


def one(cid, c):
    out_dir = WORK / "codex" / cid
    repo = out_dir / "repo"
    if repo.exists():
        sh(["rm", "-rf", str(repo)])
    repo.mkdir(parents=True)
    rd = repo_dir(c["repo"])
    for s in (c["intro_base_sha"], c["intro_merge_sha"]):
        ensure(rd, s)
    snap = WORK / "snapshots" / cid
    pr_md = (snap / "pr.md").read_text().strip()
    title = pr_md.splitlines()[0].lstrip("# ").strip()
    git = ["git", "-c", "user.name=v08", "-c", "user.email=v08@example.invalid", "-c", "commit.gpgsign=false"]
    sh(["git", "init", "-q", "-b", "main"], cwd=repo)
    extract(rd, c["intro_base_sha"], repo)
    sh(git + ["add", "-A"], cwd=repo); sh(git + ["commit", "-q", "-m", "base"], cwd=repo)
    sh(["git", "checkout", "-q", "-b", "pr"], cwd=repo)
    sh(["git", "rm", "-rq", "--cached", "."], cwd=repo)
    for p in repo.iterdir():
        if p.name != ".git":
            sh(["rm", "-rf", str(p)])
    extract(rd, c["intro_merge_sha"], repo)
    msg = pr_md.lstrip("# ").strip()
    sh(git + ["add", "-A"], cwd=repo); sh(git + ["commit", "-q", "-m", msg], cwd=repo)
    home = codex_home()
    t0 = time.time()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI_", "CODEX_"))}
    env["CODEX_HOME"] = str(home)
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"      # ~/.gitconfig is (rightly) unreadable in the sandbox: without these,
    env["GIT_CONFIG_NOSYSTEM"] = "1"            # git status exits 128 and the reviewer spends time on the environment
    env.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.excludesFile", "GIT_CONFIG_VALUE_0": "/dev/null"})  # ~/.config/git/ignore
    # public copy (07/12/2026): `--disable apps` turns off the ChatGPT account's connectors (GitHub among them), which
    # run on OpenAI's side and are not covered by the permission profile; see connector_calls() and the README
    r = subprocess.run(["codex", "review", "--base", "main", "--title", title, "--disable", "memories", "--disable", "apps",
                        "-c", 'default_permissions="v08"'],
                       cwd=repo, capture_output=True, text=True, timeout=3600, env=env)
    (out_dir / "review.txt").write_text(r.stdout)
    (out_dir / "stderr.log").write_text(r.stderr)
    summ = {"case": cid, "condition": "codex", **codex_defaults(), "isolation": "CODEX_HOME=WORK/codex-home, profile v08 "
            "(reads: OS minimum + the copy only; network off), memories off, no user AGENTS.md/instructions",
            "exit": r.returncode, "secs": round(time.time() - t0, 1), "report": dedupe(r.stdout.strip()),
            "raw_report_chars": len(r.stdout), "log": str(out_dir / "stderr.log"),
            "connector_calls": connector_calls(home, repo, t0)}   # public copy (07/12/2026)
    if summ["connector_calls"]:
        print(f"WARNING {cid}: {len(summ['connector_calls'])} connector call(s) outside the sandbox: {summ['connector_calls']}", flush=True)
    paths.CODEX_RUNS.mkdir(parents=True, exist_ok=True)  # public copy (05/12): was HERE / "codex-runs"
    (paths.CODEX_RUNS / f"{cid}.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: summ[k] for k in ("case", "exit", "secs")} | {"chars": len(summ["report"])}), flush=True)


if __name__ == "__main__":
    import paths
    paths.require_new_run()  # public copy (05/12): never writes into the archived run
    cases = all_cases()
    ids = sys.argv[1:]
    if ids == ["--sample"]:
        s = json.load(open(HERE.parent / "cases" / "sample.json"))
        ids = [i for i in s["order"] if not (paths.CODEX_RUNS / f"{i}.json").exists()]
    for cid in ids:
        one(cid, cases[cid])
