"""Public copy (07/12/2026, external reviews of the public copy): reading what the agent, or the code it wrote, could
have written, without following its links.

Three places on the host hold such files: the agent's workspace (mounted read-write at /work/repo), its output folder
(/work/out: the CLI's logs, the exit code, Codex's home with the login) and the folders the agent's COBOL and Java
write while the validation and the mutation runs execute them (/data, /run, /iso, /c). A symlink or a special file
left there would make the host read, copy or archive a file the agent's container could not reach. The archived
collection had none (README); these helpers make it a rule:
  - agent_tree_problems(root): every link or special file under `root` (nothing is opened);
  - path_link(root, rel): the first component from `root` down to `root/rel` that is a link (or None);
  - regular_file(root, rel): `root/rel` when it is a regular file reached without any link, else None;
  - guard_written(root): raises if the agent's code left a link or special file under `root`, other than the bank's
    own links to a generation (`current -> gen/<name>`, and `current.new`, which a run killed between `ln` and `mv`
    leaves behind), which daily.sh creates by design.
"""
import os, pathlib, re, stat

BANK_CURRENT = re.compile(r"^gen/[A-Za-z0-9._-]+$")


def agent_tree_problems(root):
    root = pathlib.Path(root)
    if root.is_symlink():
        return ["."]
    bad = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for n in dirnames + filenames:
            q = pathlib.Path(dirpath) / n
            m = os.lstat(q).st_mode
            if stat.S_ISLNK(m) or not (stat.S_ISREG(m) or stat.S_ISDIR(m)):
                bad.append(str(q.relative_to(root)))
    return sorted(bad)


def path_link(root, rel):
    p = pathlib.Path(root)
    if p.is_symlink():
        return "."
    for part in pathlib.Path(rel).parts:
        p = p / part
        try:
            if stat.S_ISLNK(os.lstat(p).st_mode):
                return str(p.relative_to(root))
        except FileNotFoundError:
            return None
    return None


def regular_file(root, rel):
    p = pathlib.Path(root) / rel
    if path_link(root, rel) is not None:
        return None
    try:
        return p if stat.S_ISREG(os.lstat(p).st_mode) else None
    except FileNotFoundError:
        return None


def read_text(root, rel, errors="strict"):
    p = regular_file(root, rel)
    return None if p is None else p.read_text(errors=errors)


def read_bytes(root, rel):
    p = regular_file(root, rel)
    return None if p is None else p.read_bytes()


def guard_written(root):
    root = pathlib.Path(root)
    bad = []
    for rel in agent_tree_problems(root):
        q = root / rel
        if q.name in ("current", "current.new") and q.is_symlink() and BANK_CURRENT.match(os.readlink(q)):
            continue
        bad.append(rel)
    if bad:
        raise ValueError(f"the agent's code left a symlink or special file in {root.name}/: {bad[:5]}")
