#!/usr/bin/env python3
"""A made-up library and its questions, so the experiment runs without anybody's documents.
Writes library.db here, and heldout-questions.jsonl (100) and domain.jsonl (20) in ../evals. The same files on every
run. It has no embeddings, so search ranks by keywords alone.
It stops when one of the three files exists; --force replaces them. Usage: python3 make_example.py [--force]"""
import json, random, re, sqlite3, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVALS = HERE.parent / "evals"
FIRST = "amber birch cedar delta ember fjord grove heron indigo juniper".split()
LAST = "ledger relay mailer index vault".split()
SETTINGS = {"retry-budget": "attempts", "idle-timeout": "seconds", "queue-depth": "messages", "drain-window": "seconds", "batch-size": "rows"}
WORDS = "request worker replica snapshot cursor lease shard probe rollout offset backlog window handler schedule".split()


def filler(rng, lines):
    return [f"The {rng.choice(WORDS)} {rng.choice(WORDS)} waits for the {rng.choice(WORDS)} before the next {rng.choice(WORDS)} starts." for _ in range(lines)]


def build():
    rng = random.Random(13)
    names = [f"{a}-{b}" for a in FIRST for b in LAST]
    rng.shuffle(names)
    chunks, questions = [], []
    for n, name in enumerate(names):
        after = names[(n + 1) % len(names)]  # the service that took this one's work over
        values = {key: rng.randint(100, 9999) for key in SETTINGS}
        text = [f"# {name}", ""] + filler(rng, 6)
        for key, unit in SETTINGS.items():
            text += [f"`{key}` of {name} defaults to {values[key]} {unit}."] + filler(rng, 3)
        chunks.append(("docs", f"docs/{name}.md", text))
        build_id = f"{rng.randint(1, 9)}.{rng.randint(0, 30)}.{rng.randint(0, 9)}+b{rng.randint(1000, 9999)}"
        chunks.append(("notes", f"notes/{name}-handover.md",
                       [f"# Handover of {name}", ""] + filler(rng, 8) + [f"The export job of {name} moved to {after} in build {build_id}."] + filler(rng, 8)))
        key = rng.choice(list(SETTINGS))
        ask = f"What is the default {key} of {name}?"
        if n % 2:  # needs a second lookup: the service is named only in the handover note of the one before it
            ask = f"The export job of {names[n - 1]} moved to another service. What is the default {key} of that service?"
        questions.append((len(chunks) - 1, ask, f"{values[key]} {SETTINGS[key]}"))
        questions.append((len(chunks), f"The export job of {name} moved to another service. In which build did it move?", build_id))
    rng.shuffle(questions)
    return chunks, questions


def main():
    path = HERE / "library.db"
    there = [str(p) for p in (path, EVALS / "heldout-questions.jsonl", EVALS / "domain.jsonl") if p.exists()]
    if there and sys.argv[1:] != ["--force"]:
        sys.exit(f"nothing written, these files exist: {', '.join(there)}. Use --force to replace them")

    chunks, questions = build()
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE chunk(id INTEGER PRIMARY KEY, source TEXT, kind TEXT, path TEXT, start INT, end INT, text TEXT);
        CREATE VIRTUAL TABLE fts USING fts5(text, path, content='chunk', content_rowid='id', tokenize='porter unicode61');
        CREATE TABLE vec(id INTEGER PRIMARY KEY, v BLOB);""")
    for n, (kind, name, lines) in enumerate(chunks, 1):
        db.execute("INSERT INTO chunk VALUES(?, 'example', ?, ?, 1, ?, ?)", (n, kind, name, len(lines), "\n".join(lines)))
    db.execute("INSERT INTO fts(fts) VALUES('rebuild')")
    db.commit()

    rows = [{"chunk": c, "kind": chunks[c - 1][0], "path": chunks[c - 1][1], "q": q, "a": a} for c, q, a in questions]
    assert len(rows) == 100 and len({r["chunk"] for r in rows}) == 100, "the scripts know a question by its chunk"
    assert all(r["a"] in "\n".join(chunks[r["chunk"] - 1][2]) for r in rows), "every answer is in its source"
    (EVALS / "heldout-questions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (EVALS / "domain.jsonl").write_text("".join(json.dumps({"id": f"q{n:02}", "q": r["q"], "must": [re.escape(r["a"])]}) + "\n" for n, r in enumerate(rows[-20:], 1)))
    print(f"{len(chunks)} chunks, {len(rows)} questions, 20 domain questions")


if __name__ == "__main__":
    main()
