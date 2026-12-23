#!/usr/bin/env python3
"""Stand-in for the private benchmark that history_blocks.sh runs before half of its replays: 20 short requests with a
16,384 window, one row each. It puts other prompts in the runner's cache; it measures nothing about the model.
Usage: bench.py MODEL [THINK]"""
import json, os, sys, time, urllib.request

URL = os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/chat"
TASKS = ("reverses a string", "counts the words in a text", "merges two sorted lists", "finds the longest line of a file", "removes duplicates and keeps the order")
LANGUAGES = ("Python", "Go", "shell", "SQL")

for n in range(20):
    ask = f"Write a short {LANGUAGES[n % 4]} program that {TASKS[n % 5]}. Explain each step."
    body = {"model": sys.argv[1], "messages": [{"role": "user", "content": ask}], "stream": False, "think": sys.argv[2:3] == ["true"],
            "options": {"num_ctx": 16384, "num_predict": 1024}}
    start = time.time()
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=1800) as resp:
        reply = json.load(resp)
    print(json.dumps({"task": n + 1, "secs": round(time.time() - start, 1), "out_tokens": reply.get("eval_count")}), flush=True)
