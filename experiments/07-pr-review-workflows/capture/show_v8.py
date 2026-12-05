#!/usr/bin/env python3
"""Prints, for the A-v09 terminal captures, real material from the V8 experiment (this folder; in the private copy
the script lived in the production pipeline). Nothing is typed by hand: every line comes from the experiment's files or from a live run.
  prompts   the literal Plain prompt and the generalist's checklist (review/conditions.py)
  skill     the pinned ready-made skill's description and order of importance (review/skills/ponytail-review)
  comment   the generalist's finding on the Django change (judge/reports.json, blind id of that review)
  proof     the Django regression test on the change and after the fix (the proof's container logs)
  codex     Codex's review command and its comment on the Caddy change (review/codex-runs/caddy-8284.json)
  crash     live: the search crash in the Django control change (review/repro), in a container without network
Paths of the work folders are stripped from the output.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, textwrap

EXP = pathlib.Path(os.environ.get("V8_EXP", pathlib.Path(__file__).resolve().parents[1]))   # public copy: this folder
WORK = pathlib.Path(os.environ.get("V08_WORK", EXP / "work"))                                 # public copy: was a fixed path
STRIP = re.compile(r"(?:" + re.escape(str(WORK)) + r"|\$V08_WORK)/(?:codex/[^/\s]+/repo|snapshots/[^/\s]+/tree)/")
DIM, BOLD, RED, GREEN, YEL, END = "\033[2m", "\033[1m", "\033[31m", "\033[32m", "\033[33m", "\033[0m"


def wrap(t, w=96, ind=""):
    return "\n".join(textwrap.fill(p, w, initial_indent=ind, subsequent_indent=ind) if p.strip() else "" for p in t.split("\n"))


def prompts():
    import ast
    tree = ast.parse((EXP / "review/conditions.py").read_text())
    val = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("AREAS", "EVIDENCE"):
            try:
                val[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                pass
    print(f"{BOLD}Plain{END}  {DIM}(the whole instruction){END}\n  {YEL}Review this pull request.{END}\n")
    print(f"{BOLD}Generalist{END}  {DIM}(the same agent, plus){END}")
    for _, text in val["AREAS"]:
        print(wrap("- " + text, 96, "  "))
    if val.get("EVIDENCE"):
        print(wrap(val["EVIDENCE"].strip(), 96, "  "))


def skill():
    t = (EXP / "review/skills/ponytail-review/SKILL.md").read_text()
    body = t.split("---", 2)[2]
    lines = [l for l in body.strip().splitlines()][:3]
    print(f"{BOLD}ponytail-review{END}  {DIM}(SKILL.md, pinned commit){END}\n")
    for l in lines:
        print(wrap(l, 96, "  "))


def comment():
    key = json.load(open(EXP / "review/judge/key.json"))
    rep = json.load(open(EXP / "review/judge/reports.json"))
    rid = next(r for r, v in key.items() if v["case"] == "django-22039" and v["condition"] == "A")
    t = STRIP.sub("", rep[rid]["report"])
    i = t.find("1. **")
    j = t.find("\n2. **", i)
    print(f"{DIM}review of the Django change · generalist{END}\n")
    print(wrap(t[i:j].strip(), 96))


def hook():
    """The opening, zoomed (cut 2): the template a reader should look for, and the review's own sentence about it."""
    key = json.load(open(EXP / "review/judge/key.json"))
    rep = json.load(open(EXP / "review/judge/reports.json"))
    rid = next(r for r, v in key.items() if v["case"] == "django-22039" and v["condition"] == "A")
    t = STRIP.sub("", rep[rid]["report"])
    item = t[t.find("1. **"):t.find("\n2. **")]
    head = re.match(r"1\. \*\*(.+?)\*\*", item).group(1).replace("`", "")
    trig = re.search(r"\*\*Trigger:\*\* (a closing tag with no space after `\{%`)", item).group(1).replace("`", "")
    tmpl = re.search(r"such as `([^`]+)`", item).group(1)
    print(f"{DIM}a real Django change · an AI review of it{END}\n")
    print(f"  {BOLD}{tmpl}{END}\n")
    print(f"{DIM}the review:{END}")
    print(f"  {YEL}{wrap(head, 58, '  ').strip()}{END}")
    print(f"  {DIM}trigger:{END} {wrap(trig, 52, '  ').strip()}")


def proof():
    logs = WORK / "logs" / "django-22039"
    for state, label in (("pr", "on the change"), ("fix", "after the fix")):
        lines = (logs / f"{state}-test.log").read_text(errors="replace").splitlines()
        keep, seen = [], set()
        for l in lines:
            if l.startswith(("test_tags_without_spaces", "django.template.exceptions", "Ran ", "OK", "FAILED")):
                k = l.split(":")[0] if l.startswith("django.template") else l
                if k not in seen:
                    seen.add(k); keep.append(l)
        print(f"{BOLD}{label}{END}")
        for l in keep[:6]:
            color = RED if ("FAILED" in l or "Exception" in l or "exceptions" in l) else GREEN if l.startswith("OK") else ""
            print(f"  {color}{wrap(STRIP.sub('', l), 94, '  ').strip()}{END}")
        print()


def codex():
    c = json.load(open(EXP / "review/codex-runs/caddy-8284.json"))
    print(f"{GREEN}❯{END} codex review --base main\n")
    t = STRIP.sub("", c["report"])
    i = t.find("- [P2] Avoid rearming the hard read deadline")
    block = t[i:t.find("\n- [P", i + 5)] if t.find("\n- [P", i + 5) > 0 else t[i:]
    block = block.split("Review scope:")[0]
    print(wrap(block.strip(), 96))


def crash():
    tree = tempfile.mkdtemp()
    shutil.copytree(WORK / "snapshots/django-ctl-21754/tree", tree, dirs_exist_ok=True)
    shutil.copy(EXP / "review/repro/test_v08_repro.py", pathlib.Path(tree) / "tests/admin_changelist/")
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{tree}:/src", "-w", "/src/tests",
                        "aip-v08-djrepro:img", "python", "runtests.py", "admin_changelist.test_v08_repro", "-v", "2"],
                       capture_output=True, text=True)
    out = (r.stdout + r.stderr).splitlines()
    for l in out:
        if l.startswith(("test_empty", "REPRODUCED", "Ran ", "OK", "FAILED")):
            color = RED if l.startswith("REPRODUCED") else GREEN if l.startswith("OK") else ""
            print(f"{color}{l}{END}")
    shutil.rmtree(tree, ignore_errors=True)


if __name__ == "__main__":
    {"prompts": prompts, "skill": skill, "comment": comment, "hook": hook, "proof": proof, "codex": codex, "crash": crash}[sys.argv[1]]()
