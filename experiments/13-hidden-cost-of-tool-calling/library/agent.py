#!/usr/bin/env python3
"""Library tools (search, read) and a small Ollama agent loop. Usage: agent.py MODEL "question" """
import json, os, sqlite3, sys, urllib.request
from pathlib import Path

import numpy as np

DB = Path(__file__).resolve().parent / "library.db"
# Read-only and immutable. make_example.py writes it; rebuild it only when nothing reads it.
_db = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True, check_same_thread=False)
_vec = None
# Agent loop settings. Runs recorded before 2026-12-19 used LIB_LIMIT=8 LIB_FORCE_ANSWER=0 LIB_NUM_CTX=32768.
LIMIT = int(os.environ.get("LIB_LIMIT", 16))  # results per search in run(); search() alone and the lib command show 8
FORCE = os.environ.get("LIB_FORCE_ANSWER", "1") == "1"  # at the step limit, one more turn without tools
# Ollama cuts the start of a conversation that outgrows this. 8 searches of 16 results are about 29,000 tokens.
NUM_CTX = int(os.environ.get("LIB_NUM_CTX", 65536))
# Two settings have a default per model. LIB_KEEP_THINKING and LIB_FORCE_KEEP_TOOLS (0 or 1) override it for
# every model. Runs recorded before 2026-12-21 had both off unless their record says otherwise.
def _flag(name):
    value = os.environ.get(name)
    return None if value is None else value == "1"


# Send the model's reasoning back with its tool calls. Without it Ollama's MLX runner must rewind its prompt
# cache at every step of the loop, and that rewind mostly fails. On for Glimmer only (domain runs of 2026-12-21);
# Qwen4 (at low) and Huihui return reasoning too, but lose no cache without it (criteria.md section 6).
KEEP_THINKING = _flag("LIB_KEEP_THINKING")
# Keep the tool list in the forced answer at the step limit. Without it the prompt changes at its start and the
# model reads the whole conversation again. On for Qwen4 and Huihui (criteria.md section 5). Off for Glimmer:
# no question reached the limit, and in one cut history the answer with the list was worse.
FORCE_KEEP_TOOLS = _flag("LIB_FORCE_KEEP_TOOLS")


def settings(model):
    """The loop settings in force for this model. The evals record them with their results."""
    name = model.lower()
    return {"limit": LIMIT, "force_answer": FORCE, "num_ctx": NUM_CTX,
            "keep_thinking": "glimmer" in name if KEEP_THINKING is None else KEEP_THINKING,
            "force_keep_tools": any(n in name for n in ("qwen4", "qwen3.8-abliterated")) if FORCE_KEEP_TOOLS is None else FORCE_KEEP_TOOLS}


def _post(path, body, timeout=1800):
    req = urllib.request.Request(os.environ.get("OLLAMA_URL", "http://localhost:11434") + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def _vectors():
    global _vec
    if _vec is None:
        rows = _db.execute("SELECT id, v FROM vec").fetchall()
        ids = np.array([r[0] for r in rows])
        mat = np.frombuffer(b"".join(r[1] for r in rows), dtype=np.float32).reshape(len(rows), -1) if rows else None
        _vec = (ids, mat / np.linalg.norm(mat, axis=1, keepdims=True) if rows else None)
    return _vec


def search(query, kind="", limit=8):
    """Hybrid search: FTS5 bm25 + embedding cosine, merged by reciprocal rank."""
    where = "AND c.kind = ?" if kind else ""
    terms = " OR ".join(f'"{t}"' for t in query.replace('"', " ").split() if len(t) > 1)
    fts = _db.execute(f"SELECT c.id FROM fts JOIN chunk c ON c.id = fts.rowid WHERE fts MATCH ? {where} "
                      "ORDER BY bm25(fts) LIMIT 40", (terms, kind) if kind else (terms,)).fetchall() if terms else []
    scores = {}
    for rank, (cid,) in enumerate(fts):
        scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)

    ids, mat = _vectors()
    if mat is not None:
        q = np.array(_post("/api/embed", {"model": "embeddinggemma", "input": [f"task: search result | query: {query}"]})["embeddings"][0], dtype=np.float32)
        sims = mat @ (q / np.linalg.norm(q))
        for rank, i in enumerate(np.argsort(-sims)[:40]):
            cid = int(ids[i])
            if kind and _db.execute("SELECT kind FROM chunk WHERE id=?", (cid,)).fetchone()[0] != kind:
                continue
            scores[cid] = scores.get(cid, 0) + 1 / (60 + rank)

    out = []
    for cid in sorted(scores, key=scores.get, reverse=True)[:limit]:
        path, start, end, text = _db.execute("SELECT path,start,end,text FROM chunk WHERE id=?", (cid,)).fetchone()
        out.append(f"== {path}:{start}-{end}\n{text[:700]}")
    return "\n\n".join(out) or "no results"


def read(path, start=1, end=200):
    rows = _db.execute("SELECT start, end, text FROM chunk WHERE path=? ORDER BY start", (path,)).fetchall()
    if not rows:
        return "not in library"
    lines = {}
    for s, _, text in rows:
        for n, line in enumerate(text.splitlines(), s):
            lines.setdefault(n, line)
    start, end = max(1, int(start)), min(int(end), int(start) + 300)
    return "\n".join(f"{n}: {lines[n]}" for n in range(start, end + 1) if n in lines) or "no lines in range"


TOOLS = [
    {"type": "function", "function": {"name": "search", "description":
        "Search the local library: service documentation (docs) and change records (notes).",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"},
            "kind": {"type": "string", "enum": ["", "docs", "notes"]}},
            "required": ["query"]}}},
    {"type": "function", "function": {"name": "read", "description": "Read lines of a library path returned by search.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}},
            "required": ["path"]}}},
]
SYSTEM = ("You help an engineer who runs a set of services. Use the search and read tools to check the docs and "
          "notes before answering questions about them. Cite the paths you used. Be concise.")


def run(model, question, think="low", tools=True, steps=8, trace=None):
    """trace: optional list that receives the full message history."""
    msgs = trace if trace is not None else []
    msgs += [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    used, cfg = [], settings(model)
    for step in range(steps + FORCE):
        last = step == steps
        if last:
            msgs.append({"role": "user", "content": "Answer now from what you found. Do not call tools."})
        body = {"model": model, "messages": msgs, "stream": False, "options": {"num_ctx": NUM_CTX, "num_predict": 4096}}
        if think is not None:
            body["think"] = think
        if tools and (not last or cfg["force_keep_tools"]):
            body["tools"] = TOOLS
        msg = _post("/api/chat", body)["message"]
        calls = [] if last else msg.get("tool_calls") or []
        if last and not msg.get("content"):
            break
        if not calls:
            msgs.append({"role": "assistant", "content": msg.get("content", "")})
            return msg.get("content", ""), used
        msgs.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": calls})
        if cfg["keep_thinking"] and msg.get("thinking"):
            msgs[-1]["thinking"] = msg["thinking"]
        for c in calls:
            name, args = c["function"]["name"], c["function"].get("arguments") or {}
            used.append((name, args))
            try:
                result = search(**{"limit": LIMIT, **args}) if name == "search" else read(**args) if name == "read" else "unknown tool"
            except Exception as exc:  # a bad tool call is returned to the model, not raised
                result = f"error: {exc}"
            msgs.append({"role": "tool", "tool_name": name, "content": result})
    return "(no answer within step limit)", used


if __name__ == "__main__":
    answer, used = run(sys.argv[1], sys.argv[2])
    print(json.dumps(used)[:600], "\n\n", answer)
