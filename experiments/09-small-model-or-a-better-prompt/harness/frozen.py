"""Every runner calls check() first: the frozen sets must match FROZEN.json byte for byte, or nothing runs."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent


def check():
    spec = json.loads((ROOT / "FROZEN.json").read_text())
    bad = [f for f, h in spec["sha256"].items() if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h]
    if bad:
        raise SystemExit(f"frozen files changed: {bad}")
    return spec


if __name__ == "__main__":
    s = check(); print(f"frozen sets intact ({len(s['sha256'])} files, frozen at {s['frozen_at']})")
