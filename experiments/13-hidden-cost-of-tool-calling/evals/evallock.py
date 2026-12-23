"""One lock on Ollama for the evals: ollama.lock in this folder.
An eval calls hold() and keeps the lock shared for its whole run, so evals may overlap each other. Whatever
unloads models or restarts Ollama holds it exclusive: the scripts parallel.sh, concurrency.sh, glimmer.sh and
sweep.sh through lockf(1), and ctx_probe.py through hold(exclusive=True). A script exports EVAL_LOCK, which
makes the evals it starts skip this. So nothing that unloads models starts while an eval runs, and no eval
starts while it runs."""
import fcntl, os, sys
from pathlib import Path

HELD = None  # the open lock file: locked until the process ends


def hold(exclusive=False):
    global HELD
    if os.environ.get("EVAL_LOCK"):
        return
    HELD = open(Path(__file__).resolve().parent / "ollama.lock", "a")
    try:
        fcntl.flock(HELD, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("ollama.lock is held: another eval is running" if exclusive else
                 "ollama.lock is held: a script or probe that unloads models or restarts Ollama is running")
