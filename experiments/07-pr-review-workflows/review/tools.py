"""The reviewers' tools, the same for every condition: read-only, inside the snapshot's tree, nothing executes.

read_file, search (ripgrep on the host, which only reads), list_dir, view_diff. Every path is resolved inside the tree
(no escape through '..' or symlinks). Every result is capped, and says so when it was cut.
"""
import json, pathlib, subprocess

MAX_CHARS = 30_000


def inside(root, rel):
    """Public copy (05/12/2026, external review of the public copy): the file `rel` inside `root`, resolved after
    following symlinks, or None when it escapes (an absolute path, '..', or a symlink pointing out) or is not a regular
    file. The same rule as Tools._path, used by the judge and the audit, whose reads go into the judge's prompt."""
    root = pathlib.Path(root).resolve()
    q = (root / str(rel)).resolve()
    return q if root in q.parents and q.is_file() else None

TOOLS = [
    {"name": "read_file", "description": "Read a text file of the repository (at the pull request's head), with line numbers.",
     "input_schema": {"type": "object", "properties": {
         "path": {"type": "string", "description": "Path relative to the repository root."},
         "start_line": {"type": "integer", "description": "First line to show (default 1)."},
         "max_lines": {"type": "integer", "description": "How many lines to show (default 400, at most 1000)."}},
         "required": ["path"]}},
    {"name": "search", "description": "Search the repository's files with a regular expression (ripgrep syntax). Returns matching lines as path:line:text.",
     "input_schema": {"type": "object", "properties": {
         "pattern": {"type": "string"},
         "path": {"type": "string", "description": "Directory or file to search in, relative to the root (default: whole repository)."},
         "glob": {"type": "string", "description": "Only files matching this glob, e.g. '*.py'."},
         "ignore_case": {"type": "boolean"}},
         "required": ["pattern"]}},
    {"name": "list_dir", "description": "List a directory of the repository (directories end with '/').",
     "input_schema": {"type": "object", "properties": {
         "path": {"type": "string", "description": "Relative to the root (default: the root)."}}}},
    {"name": "view_diff", "description": "Show the pull request's diff, whole or for one file.",
     "input_schema": {"type": "object", "properties": {
         "file": {"type": "string", "description": "Only this file's part of the diff (path relative to the root)."}}}},
]


class Tools:
    def __init__(self, snap: pathlib.Path):
        self.root = (snap / "tree").resolve()
        self.diff = (snap / "pr.diff").read_text(errors="replace")

    def _path(self, p):
        q = (self.root / (p or ".").lstrip("/")).resolve()
        if q != self.root and self.root not in q.parents:
            raise ValueError("path outside the repository")
        return q

    @staticmethod
    def _cap(text):
        if len(text) > MAX_CHARS:
            return text[:MAX_CHARS] + f"\n[... cut: {len(text) - MAX_CHARS} more characters; narrow the request]"
        return text

    def run(self, name, args):
        try:
            return self._cap(getattr(self, "t_" + name)(**args)), False
        except Exception as e:                       # the model sees the error and can correct itself
            return f"error: {e}", True

    def t_read_file(self, path, start_line=1, max_lines=400):
        q = self._path(path)
        if not q.is_file():
            raise ValueError(f"not a file: {path}")
        lines = q.read_text(errors="replace").splitlines()
        start = max(1, int(start_line)); n = max(1, min(int(max_lines), 1000))
        chunk = lines[start - 1:start - 1 + n]
        body = "\n".join(f"{i:>6}\t{l}" for i, l in enumerate(chunk, start))
        more = len(lines) - (start - 1 + len(chunk))
        return body + (f"\n[{more} more lines; total {len(lines)}]" if more > 0 else f"\n[end of file; {len(lines)} lines]")

    def t_search(self, pattern, path=".", glob=None, ignore_case=False):
        q = self._path(path)
        cmd = ["rg", "--line-number", "--no-heading", "--color=never", "--max-count=30", "--max-columns=300", "--no-follow"]
        if ignore_case:
            cmd.append("--ignore-case")
        if glob:
            cmd += ["--glob", glob]
        cmd += ["--regexp", pattern, str(q)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if r.returncode not in (0, 1):
            raise ValueError(r.stderr.strip()[:500])
        out = r.stdout.replace(str(self.root) + "/", "")
        lines = out.splitlines()
        if len(lines) > 300:
            out = "\n".join(lines[:300]) + f"\n[{len(lines) - 300} more matches; narrow the search]"
        return out or "no matches"

    def t_list_dir(self, path="."):
        q = self._path(path)
        if not q.is_dir():
            raise ValueError(f"not a directory: {path}")
        items = sorted(q.iterdir(), key=lambda x: x.name)
        out = [x.name + ("/" if x.is_dir() else "") for x in items[:500]]
        return "\n".join(out) + (f"\n[{len(items) - 500} more]" if len(items) > 500 else "")

    def t_view_diff(self, file=None):
        if not file:
            return self.diff
        parts, keep = [], False
        for line in self.diff.splitlines():
            if line.startswith("diff --git "):
                keep = line.endswith(f" b/{file}") or f" a/{file} " in line
            if keep:
                parts.append(line)
        return "\n".join(parts) or f"no changes to {file} in this pull request"
