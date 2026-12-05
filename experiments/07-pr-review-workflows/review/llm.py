"""Model calls for V8 with a hard budget: Claude Opus 5.5 through the official SDK, key read from the macOS keychain.

Budget (US$60 of model calls for the whole experiment, smoke and paid judging included; raised from US$25 by
Francisco on 29/11 after the smoke: "US$ 60: 14 casos + 4 controles"):
  - Before each call, its worst case is held as a PENDING reservation (its own id): every input token priced as a
    5-minute cache write (the most expensive input) and every allowed output token at the output price. Input tokens
    are estimated as request bytes / 2.
  - A call is refused (BudgetExceeded) when spent + held + worst case would pass the review's cap or the total cap.
    "Held" = pending reservations + UNRECONCILED ones.
  - Success: the reservation is dropped and the real cost from the response's usage is booked.
  - The API refused the request before generating (HTTP 400/401/403/404/413/422, not billed): the reservation is dropped.
  - Any other failure (stream cut, timeout, 5xx, overload, a killed process): the cost is unknown, so the worst case
    stays held as unreconciled until it is checked against the Console and settled with `llm.py --reconcile`
    (external review of 29/11: a cut stream used to book $0 and release everything).
The ledger is a JSON file (ledger.json), with a lock, so parallel calls (specialists, verifiers, separate processes)
share it safely; every call is also appended to ledger-calls.jsonl. The key is never printed or logged.
Public copy (05/12/2026, after the external review of the public copy; behaviour changes for future runs, tests 8a-8d in
test_harness.py):
  - the ledger lives in the run's directory (paths.py: review/ is the archived run; a new run sets V08_RUN_DIR) and is
    created only by `llm.py --init --cap USD --judge-reserve USD`; a missing ledger is an error, never a silent default
    (a default ledger had no judging reserve);
  - the SDK's own retries are off (max_retries=0): with them, one reservation could cover two sends (e.g. a 500, then a
    401 on the SDK's retry), and the 401 released the whole reservation, so the first send's unknown cost was lost.
    Each send now has exactly one reservation; a failed review is redone (once) by collect.py, as before.

Prices: platform.claude.com/docs/en/about-claude/pricing, read 29/11/2026 (Opus 5.5 per million tokens: input $4,
5-minute cache write $5, cache read $0.20, output $20).
"""
import argparse, fcntl, json, math, os, pathlib, subprocess, sys, threading, time, uuid

import anthropic

MODEL = "claude-opus-5-5"
PRICE = {"input": 4.0, "write5m": 5.0, "write1h": 8.0, "read": 0.20, "output": 20.0}   # US$ per million tokens
TOTAL_CAP = 60.0
NOT_BILLED = {400, 401, 403, 404, 413, 422}
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import CALLS, LEDGER          # noqa: E402  public copy (05/12): was HERE / "ledger.json" and HERE / "ledger-calls.jsonl"
_tlock = threading.Lock()
_client = None


class BudgetExceeded(Exception):
    pass


def client():
    global _client
    if _client is None:
        key = subprocess.run(["security", "find-generic-password", "-s", "anthropic", "-a", "ANTHROPIC_API_KEY", "-w"],
                             capture_output=True, text=True).stdout.strip()
        if not key:
            raise RuntimeError("no Anthropic key in the keychain (service 'anthropic', account 'ANTHROPIC_API_KEY')")
        _client = anthropic.Anthropic(api_key=key, max_retries=0, timeout=900)   # public copy (05/12): was max_retries=4
    return _client


class _Ledger:
    def __init__(self, readonly=False):
        self.readonly = readonly

    def __enter__(self):
        if not self.readonly and LEDGER.resolve() == (HERE / "ledger.json").resolve():   # public copy (05/12, 2nd review)
            raise RuntimeError("review/ledger.json is the archived run's ledger and is read-only (status reads only); "
                               "set V08_RUN_DIR to the run you want to change")
        if not LEDGER.exists():                       # public copy (05/12): was a default ledger with no judging reserve
            raise RuntimeError(f"no ledger at {LEDGER}: create it with `python3 review/llm.py --init --cap USD --judge-reserve USD`")
        _tlock.acquire()
        self.f = open(str(LEDGER) + ".lock", "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        d = json.load(open(LEDGER))
        d.setdefault("pending", {}); d.setdefault("unreconciled", {}); d.setdefault("reconciled", [])
        self.d = d
        return d

    def __exit__(self, etype, *exc):
        try:
            if etype is None and not self.readonly:   # an exception inside the block writes NOTHING (no partial changes)
                tmp = LEDGER.with_suffix(".tmp"); tmp.write_text(json.dumps(self.d, indent=1)); tmp.replace(LEDGER)
        finally:
            fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close(); _tlock.release()


def _held(d, review=None):
    return sum(x["worst"] for k in ("pending", "unreconciled") for x in d[k].values() if review in (None, x["review"]))


def cost_of(u):
    cw = getattr(u, "cache_creation_input_tokens", 0) or 0
    cc = getattr(u, "cache_creation", None)
    w1h = (getattr(cc, "ephemeral_1h_input_tokens", 0) or 0) if cc else 0
    return ((u.input_tokens or 0) * PRICE["input"] + (cw - w1h) * PRICE["write5m"] + w1h * PRICE["write1h"]
            + (getattr(u, "cache_read_input_tokens", 0) or 0) * PRICE["read"] + (u.output_tokens or 0) * PRICE["output"]) / 1e6


def spent(review_id):
    with _Ledger(readonly=True) as d:
        return d["reviews"].get(review_id, {}).get("spent", 0.0)


def held(review_id):
    with _Ledger(readonly=True) as d:
        return _held(d, review_id)


def call(review_id, review_cap, role, **kw):
    """One Messages API call (streamed), booked to review_id. Returns the final message."""
    kw.setdefault("model", MODEL)
    est_in = len(json.dumps({k: kw.get(k) for k in ("system", "tools", "messages")}, default=str).encode()) / 2
    worst = (est_in * PRICE["write5m"] + kw["max_tokens"] * PRICE["output"]) / 1e6
    cid = uuid.uuid4().hex[:12]
    with _Ledger() as d:
        r = d["reviews"].setdefault(review_id, {"spent": 0.0, "calls": 0, "cap": review_cap})
        if r["spent"] + _held(d, review_id) + worst > review_cap:
            raise BudgetExceeded(f"review cap ${review_cap}: spent {r['spent']:.4f} + held {_held(d, review_id):.4f} + worst {worst:.4f}")
        ceiling = d["total_cap"] - (0.0 if role.startswith("judge") else d.get("judge_reserve", 0.0))
        if d["spent"] + _held(d) + worst > ceiling:      # the judging reserve is kept on EVERY non-judge call
            raise BudgetExceeded(f"ceiling ${ceiling:.2f} (cap {d['total_cap']} - judge reserve): spent {d['spent']:.4f} + held {_held(d):.4f} + worst {worst:.4f}")
        d["pending"][cid] = {"review": review_id, "role": role, "worst": worst, "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    t0 = time.time(); msg = None; err = None
    try:
        with client().messages.stream(**kw) as s:
            msg = s.get_final_message()
    except BaseException as e:                       # KeyboardInterrupt too: a cut call's cost is unknown
        err = e
    not_billed = isinstance(err, anthropic.APIStatusError) and getattr(err, "status_code", None) in NOT_BILLED
    usd = cost_of(msg.usage) if msg is not None else 0.0
    with _Ledger() as d:
        pend = d["pending"].pop(cid)
        r = d["reviews"][review_id]
        if msg is None and not not_billed:
            d["unreconciled"][cid] = {**pend, "reason": repr(err)[:300]}
        r["spent"] += usd; d["spent"] += usd; r["calls"] += 1; d["calls"] += 1
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": cid, "review": review_id, "role": role, "usd": round(usd, 6),
           "secs": round(time.time() - t0, 1), "error": repr(err)[:300] if err else None,
           "unreconciled_worst": round(worst, 6) if (msg is None and not not_billed) else None}
    if msg is not None:
        u = msg.usage
        rec.update({"stop": msg.stop_reason, "in": u.input_tokens, "out": u.output_tokens,
                    "cw": getattr(u, "cache_creation_input_tokens", 0), "cr": getattr(u, "cache_read_input_tokens", 0)})
    with open(CALLS, "a") as f:
        f.write(json.dumps(rec) + "\n")
    if err:
        raise err
    return msg


# --- the judge: Gemini on Vertex AI (GCP project of the channel), booked in the same ledger -------------------------
JUDGE_MODEL = "gemini-4-hydrogen"          # Francisco, 29/11
JUDGE_PRICE = {"input": 1.50, "output": 7.50}   # US$ per million, AI Studio pricing page read 29/11 (Vertex bill to confirm)
GCP_PROJECT = os.environ.get("AIP_PROJECT", "YOUR-GCP-PROJECT")   # public copy: the project id was written here
VERTEX = (f"https://aiplatform.googleapis.com/v1/projects/{GCP_PROJECT}/locations/global/publishers/google/models/"
          f"{JUDGE_MODEL}:generateContent")
_token = {"v": None, "t": 0.0}


def _gcloud_token():
    if not _token["v"] or time.time() - _token["t"] > 1800:
        _token["v"] = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True).stdout.strip()
        _token["t"] = time.time()
    return _token["v"]


class JudgeOutputError(ValueError):
    def __init__(self, msg, finish=None):
        super().__init__(msg); self.finish = finish


def judge_call(review_id, role, prompt, max_out=4096, cap=1.0):
    """One Gemini judgement (JSON out, temperature 0) with the same budget rules as call(). Every SEND is accounted on its
    own (external review of 01/12): each send reserves its worst case first; a send the API refused (HTTP 400/401/403/404/
    413/422 or 429) is released; a send with an unknown outcome (5xx, timeout, connection error) stays held as
    unreconciled; a send that came back is charged from usageMetadata. Retries: 401 once with a fresh gcloud token, 429
    and 5xx up to 3 times. The answer is accepted only with finishReason STOP: anything else (MAX_TOKENS even with
    valid JSON) raises JudgeOutputError. role must start with 'judge'."""
    import urllib.request, urllib.error
    assert role.startswith("judge")
    worst = (len(prompt.encode()) / 2 * JUDGE_PRICE["input"] + max_out * JUDGE_PRICE["output"]) / 1e6
    body = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0, "maxOutputTokens": max_out,
                                            "responseMimeType": "application/json"}}).encode()

    def reserve():
        cid = uuid.uuid4().hex[:12]
        with _Ledger() as d:
            r = d["reviews"].setdefault(review_id, {"spent": 0.0, "calls": 0, "cap": cap})
            if r["spent"] + _held(d, review_id) + worst > cap or d["spent"] + _held(d) + worst > d["total_cap"]:
                raise BudgetExceeded(f"judge {review_id}: cap {cap} / total {d['total_cap']}")
            d["pending"][cid] = {"review": review_id, "role": role, "worst": worst, "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
        return cid

    def settle(cid, usd=0.0, unknown=None, refused=None, out=None):
        """unknown: the send's outcome is not known (held). refused: the API refused it (released, not billed)."""
        with _Ledger() as d:
            pend = d["pending"].pop(cid)
            if unknown is not None:
                d["unreconciled"][cid] = {**pend, "reason": unknown[:300]}
            d["reviews"][review_id]["spent"] += usd; d["spent"] += usd; d["reviews"][review_id]["calls"] += 1; d["calls"] += 1
        cand = (out or {}).get("candidates", [{}])[0]
        u = (out or {}).get("usageMetadata", {})
        with open(CALLS, "a") as f:
            f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": cid, "review": review_id, "role": role,
                                "model": JUDGE_MODEL, "usd": round(usd, 6), "error": unknown or refused,
                                "held": unknown is not None, "finish": cand.get("finishReason"),
                                "out_tokens": u.get("candidatesTokenCount"), "thought_tokens": u.get("thoughtsTokenCount"),
                                "max_out": max_out}) + "\n")

    out = last_err = None; refreshed = False
    for attempt in range(4):
        cid = reserve()
        req = urllib.request.Request(VERTEX, data=body, method="POST", headers={
            "Authorization": f"Bearer {_gcloud_token()}", "Content-Type": "application/json",
            "x-goog-user-project": GCP_PROJECT})
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                out = json.load(resp)
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in NOT_BILLED or e.code == 429:
                settle(cid, refused=repr(e))
                if e.code == 401 and not refreshed:      # gcloud can hand back a cached token that is about to expire
                    refreshed = True; _token["v"] = None; continue
                if e.code == 429 and attempt < 3:
                    time.sleep(10 * (attempt + 1)); continue
                break
            settle(cid, unknown=repr(e))                 # 5xx: outcome unknown -> held
            if e.code in (500, 503) and attempt < 3:
                time.sleep(10 * (attempt + 1)); continue
            break
        except BaseException as e:                       # timeout, connection error, interrupt: unknown -> held
            last_err = e
            settle(cid, unknown=repr(e))
            break
        u = out.get("usageMetadata", {})
        settle(cid, usd=(u.get("promptTokenCount", 0) * JUDGE_PRICE["input"]
                         + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * JUDGE_PRICE["output"]) / 1e6,
               out=out)
        break
    if out is None:
        raise last_err
    cand = out.get("candidates", [{}])[0]
    finish = cand.get("finishReason")
    u = out.get("usageMetadata", {})
    info = f"finish {finish}, out {u.get('candidatesTokenCount')}, thoughts {u.get('thoughtsTokenCount')}, max {max_out}"
    if finish != "STOP":                                 # MAX_TOKENS with valid JSON is still a cut answer
        raise JudgeOutputError(f"{review_id}: answer not complete ({info})", finish)
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    try:
        return json.loads(text)
    except ValueError as e:
        raise JudgeOutputError(f"{review_id}: output is not JSON ({info}): {e}", finish) from e


def init_ledger(cap, judge_reserve):
    """Public copy (05/12/2026): the only way to create a ledger, with the total cap and the judging reserve explicit."""
    if not (math.isfinite(cap) and math.isfinite(judge_reserve) and 0 <= judge_reserve < cap):
        raise SystemExit("--init needs finite values with 0 <= --judge-reserve < --cap")
    if LEDGER.exists():
        raise SystemExit(f"{LEDGER} already exists: a new collection needs a clean V08_RUN_DIR")
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    d = {"total_cap": cap, "judge_reserve": judge_reserve, "spent": 0.0, "calls": 0, "reviews": {}, "pending": {},
         "unreconciled": {}, "reconciled": [], "notes": [time.strftime("%Y-%m-%d") + f": created with --init (cap {cap}, judge reserve {judge_reserve})"]}
    LEDGER.write_text(json.dumps(d, indent=1))
    return d


def main():
    ap = argparse.ArgumentParser(description="ledger status and reconciliation")
    ap.add_argument("--init", action="store_true", help="create the ledger of a new run (V08_RUN_DIR, clean)")
    ap.add_argument("--cap", type=float, help="with --init: total cap in US$ (the archived run used 60)")
    ap.add_argument("--judge-reserve", type=float, help="with --init: US$ kept for judging (the archived run used 6)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--reconcile", nargs="+", metavar="ID", help="pending/unreconciled ids (or 'all') to settle")
    ap.add_argument("--usd", type=float, help="the real total cost of those ids, checked in the Console")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.init:
        import paths
        if paths.OUT == paths.ARCHIVE:
            sys.exit("set V08_RUN_DIR to a clean directory: review/ holds the archived run")
        if any((paths.OUT / x).exists() and any((paths.OUT / x).iterdir()) for x in ("runs", "codex-runs", "judge")):
            sys.exit(f"{paths.OUT} is not clean (runs/, codex-runs/ or judge/ has files)")
        if a.cap is None or a.judge_reserve is None:
            sys.exit("--init needs --cap and --judge-reserve")
        init_ledger(a.cap, a.judge_reserve)
    if a.reconcile and (a.usd is None or not math.isfinite(a.usd) or a.usd < 0):      # NaN/inf would disable every cap check
        sys.exit("--reconcile needs --usd: the real cost checked in the Console (0 only if it really cost nothing)")
    with _Ledger(readonly=not a.reconcile) as d:      # public copy (05/12): --status only reads
        if a.reconcile:
            known = set(d["pending"]) | set(d["unreconciled"])
            unknown = [i for i in a.reconcile if i != "all" and i not in known]
            if unknown or (a.reconcile == ["all"] and not known) or ("all" in a.reconcile and len(a.reconcile) > 1):
                raise SystemExit(f"nothing changed: unknown or ambiguous ids {unknown or a.reconcile}")
            ids = list(d["pending"]) + list(d["unreconciled"]) if a.reconcile == ["all"] else a.reconcile
            items = {i: (d["pending"].pop(i) if i in d["pending"] else d["unreconciled"].pop(i)) for i in ids}
            share = (a.usd or 0.0) / max(1, len(items))
            for i, x in items.items():
                d["reviews"].setdefault(x["review"], {"spent": 0.0, "calls": 0})["spent"] += share
            d["spent"] += a.usd or 0.0
            d["reconciled"].append({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "ids": list(items), "usd": a.usd, "note": a.note,
                                    "worst_held": round(sum(x["worst"] for x in items.values()), 4)})
        print(json.dumps({"total_cap": d["total_cap"], "spent": round(d["spent"], 4), "held": round(_held(d), 4),
                          "pending": len(d["pending"]), "unreconciled": len(d["unreconciled"]), "calls": d["calls"]}, indent=1))


if __name__ == "__main__":
    main()
