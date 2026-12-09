"""Model calls for V10 with hard budgets. Adapted from experiment 08 (v08-review/review/llm.py), with V10's own ledger.

Budgets (design §10, approved 08/12/2026):
  - "claude": US$25 for every Claude Opus 5.5 call of the experiment (pilot and collection).
  - "judge":  US$6 for every Gemini judge call (billed to the channel's GCP project, kept apart from the Claude cap).
Rules, per bucket:
  - Before each call, its worst case is held as a PENDING reservation: every input token priced as a 5-minute cache
    write (the most expensive input) and every allowed output token at the output price. Input tokens are estimated
    as request bytes / 2. On Opus 5.5 thinking is always on and counts as output, inside max_tokens.
  - A call is refused (BudgetExceeded) when spent + held + worst case would pass the bucket's cap.
  - Success: the reservation is dropped and the real cost from the response's usage is booked.
  - The API refused the request before generating (HTTP 400/401/403/404/413/422): the reservation is dropped.
  - Any other failure (stream cut, timeout, 5xx, a killed process): the cost is unknown, so the worst case stays held
    as unreconciled until checked against the Console and settled with `llm.py --reconcile`.
The ledger is ledger.json in the V10 folder (with a lock); every call is appended to ledger-calls.jsonl. The caps
written in the ledger must equal the constants below, or nothing runs (gate P4). The key is never printed or logged.
Batch calls (collection) get their own booking path when the collection runner is built; until then only call().

Prices: platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5, read 08/12/2026 (Opus 5.5 per million tokens:
input $4, 5-minute cache write $5, 1-hour write $8, cache read $0.20, output $20; batch half price).
Gemini judge prices: aistudio.google.com/docs/pricing, read 08/12/2026 (gemini-4-hydrogen $1.50 in, $7.50 out incl. thinking).
"""
import argparse, fcntl, json, math, pathlib, subprocess, sys, threading, time, uuid

MODEL = "claude-opus-5-5"
PRICE = {"input": 4.0, "write5m": 5.0, "write1h": 8.0, "read": 0.20, "output": 20.0}   # US$ per million tokens
CAPS = {"claude": 25.0, "judge": 6.0}
NOT_BILLED = {400, 401, 403, 404, 413, 422}
RETRYABLE = {408, 409, 429, 500, 502, 503, 504, 529}   # resent by call(), each send with its own reservation
SENDS = 4                                             # at most this many sends per call() (the SDK default was 4 retries)
ROOT = pathlib.Path(__file__).resolve().parent.parent          # .../v10-specialist
LEDGER = ROOT / "ledger.json"
CALLS = ROOT / "ledger-calls.jsonl"
_tlock = threading.Lock()
_client = None


class BudgetExceeded(Exception):
    pass


class LedgerMismatch(Exception):
    pass


def client():
    global _client
    if _client is None:
        import anthropic
        key = subprocess.run(["security", "find-generic-password", "-s", "anthropic", "-a", "ANTHROPIC_API_KEY", "-w"],
                             capture_output=True, text=True).stdout.strip()
        if not key:
            raise RuntimeError("no Anthropic key in the keychain (service 'anthropic', account 'ANTHROPIC_API_KEY')")
        # max_retries=0 (external review of the public copy, 09/12/2026): the SDK must never resend on its own, because
        # one reservation would then stand for several sends. call() retries itself, one reservation and one ledger
        # line per send. The archived collection ran with max_retries=4; every Opus answer in it ended end_turn.
        _client = anthropic.Anthropic(api_key=key, max_retries=0, timeout=900)
    return _client


class _Ledger:
    def __enter__(self):
        _tlock.acquire()
        try:
            self.f = open(str(LEDGER) + ".lock", "w")
            fcntl.flock(self.f, fcntl.LOCK_EX)
            if LEDGER.exists():
                d = json.load(open(LEDGER))
            else:
                d = {"caps": dict(CAPS), "spent": {b: 0.0 for b in CAPS}, "calls": 0,
                     "pending": {}, "unreconciled": {}, "reconciled": []}
            if d.get("caps") != CAPS:
                raise LedgerMismatch(f"ledger caps {d.get('caps')} != module caps {CAPS}: nothing runs")
            self.d = d
            return d
        except BaseException:
            if hasattr(self, "f"):
                fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close()
            _tlock.release()
            raise

    def __exit__(self, etype, *exc):
        try:
            if etype is None:                         # an exception inside the block writes NOTHING
                tmp = LEDGER.with_suffix(".tmp"); tmp.write_text(json.dumps(self.d, indent=1)); tmp.replace(LEDGER)
        finally:
            fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close(); _tlock.release()


def _held(d, bucket):
    return sum(x["worst"] for k in ("pending", "unreconciled") for x in d[k].values() if x["bucket"] == bucket)


def _reserve(bucket, tag, role, worst):
    cid = uuid.uuid4().hex[:12]
    with _Ledger() as d:
        if d["spent"][bucket] + _held(d, bucket) + worst > d["caps"][bucket]:
            raise BudgetExceeded(f"{bucket} cap ${d['caps'][bucket]}: spent {d['spent'][bucket]:.4f} + held "
                                 f"{_held(d, bucket):.4f} + worst {worst:.4f}")
        d["pending"][cid] = {"bucket": bucket, "tag": tag, "role": role, "worst": worst,
                             "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    return cid


def _settle(cid, usd=0.0, unknown=None):
    with _Ledger() as d:
        pend = d["pending"].pop(cid)
        if unknown is not None:
            d["unreconciled"][cid] = {**pend, "reason": unknown[:300]}
        d["spent"][pend["bucket"]] += usd
        d["calls"] += 1


def cost_of(u):
    cw = getattr(u, "cache_creation_input_tokens", 0) or 0
    cc = getattr(u, "cache_creation", None)
    w1h = (getattr(cc, "ephemeral_1h_input_tokens", 0) or 0) if cc else 0
    return ((u.input_tokens or 0) * PRICE["input"] + (cw - w1h) * PRICE["write5m"] + w1h * PRICE["write1h"]
            + (getattr(u, "cache_read_input_tokens", 0) or 0) * PRICE["read"] + (u.output_tokens or 0) * PRICE["output"]) / 1e6


def worst_case(kw):
    est_in = len(json.dumps({k: kw.get(k) for k in ("system", "tools", "messages")}, default=str).encode()) / 2
    return (est_in * PRICE["write5m"] + kw["max_tokens"] * PRICE["output"]) / 1e6


def _retryable(err):
    return getattr(err, "status_code", None) in RETRYABLE or type(err).__name__ in ("APIConnectionError", "APITimeoutError")


def _send(tag, role, kw, attempt):
    """One send: its own worst-case reservation and its own ledger line. Returns (message or None, error or None)."""
    worst = worst_case(kw)
    cid = _reserve("claude", tag, role, worst)
    t0 = time.time(); msg = None; err = None
    try:
        with client().messages.stream(**kw) as s:
            msg = s.get_final_message()
    except BaseException as e:                       # KeyboardInterrupt too: a cut call's cost is unknown
        err = e
    not_billed = getattr(err, "status_code", None) in NOT_BILLED
    usd = cost_of(msg.usage) if msg is not None else 0.0
    _settle(cid, usd, unknown=None if (msg is not None or not_billed) else repr(err))
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": cid, "bucket": "claude", "tag": tag, "role": role, "attempt": attempt,
           "usd": round(usd, 6), "secs": round(time.time() - t0, 1), "error": repr(err)[:300] if err else None,
           "unreconciled_worst": round(worst, 6) if (msg is None and not not_billed) else None}
    if msg is not None:
        u = msg.usage
        rec.update({"stop": msg.stop_reason, "in": u.input_tokens, "out": u.output_tokens,
                    "cw": getattr(u, "cache_creation_input_tokens", 0), "cr": getattr(u, "cache_read_input_tokens", 0)})
    with open(CALLS, "a") as f:
        f.write(json.dumps(rec) + "\n")
    return msg, err


def call(tag, role, **kw):
    """One Messages API call (streamed) booked to the claude bucket under `tag`. Returns the final message.
    A send that fails with a retryable error (RETRYABLE, a dropped connection, a timeout) is sent again, up to SENDS
    sends, each with a new reservation and ledger line; a send whose cost is unknown stays unreconciled."""
    kw.setdefault("model", MODEL)
    for attempt in range(1, SENDS + 1):
        msg, err = _send(tag, role, kw, attempt)
        if err is None:
            return msg
        if isinstance(err, KeyboardInterrupt) or not _retryable(err) or attempt == SENDS:
            raise err
        time.sleep(min(60, 2 ** attempt))


# --- the judge: Gemini on Vertex AI (the channel's GCP project), booked in the "judge" bucket ------------------------
JUDGE_MODEL = "gemini-4-hydrogen"                 # as in experiment 08
JUDGE_PRICE = {"input": 1.50, "output": 7.50}     # US$ per million (thinking billed as output); AI Studio page read 08/12/2026
VERTEX = ("https://aiplatform.googleapis.com/v1/projects/<gcp-project>/locations/global/publishers/google/models/"
          f"{JUDGE_MODEL}:generateContent")
_token = {"v": None, "t": 0.0}


def _gcloud_token():
    if not _token["v"] or time.time() - _token["t"] > 1800:
        _token["v"] = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True).stdout.strip()
        _token["t"] = time.time()
    return _token["v"]


class JudgeOutputError(ValueError):
    pass


def judge_call(tag, prompt, max_out=8192):
    """One Gemini judgement (JSON out, temperature 0), with the same budget rules as call(), in the judge bucket.
    Each send reserves its worst case first; a send the API refused (400/401/403/404/413/422/429) is released; an
    unknown outcome (5xx, timeout, connection error) stays held. Retries: 401 once with a fresh token, 429 and 5xx up
    to 3 times. The answer is accepted only with finishReason STOP. Returns (parsed JSON, usage record)."""
    import urllib.request, urllib.error
    worst = (len(prompt.encode()) / 2 * JUDGE_PRICE["input"] + max_out * JUDGE_PRICE["output"]) / 1e6
    body = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0, "maxOutputTokens": max_out,
                                            "responseMimeType": "application/json"}}).encode()
    out = last_err = None; refreshed = False; rec = {}
    for attempt in range(4):
        cid = _reserve("judge", tag, "judge", worst)
        t0 = time.time()
        req = urllib.request.Request(VERTEX, data=body, method="POST", headers={
            "Authorization": f"Bearer {_gcloud_token()}", "Content-Type": "application/json",
            "x-goog-user-project": "<gcp-project>"})
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                out = json.load(resp)
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in NOT_BILLED or e.code == 429:
                _settle(cid)
                if e.code == 401 and not refreshed:
                    refreshed = True; _token["v"] = None; continue
                if e.code == 429 and attempt < 3:
                    time.sleep(10 * (attempt + 1)); continue
                break
            _settle(cid, unknown=repr(e))
            if e.code in (500, 503) and attempt < 3:
                time.sleep(10 * (attempt + 1)); continue
            break
        except BaseException as e:
            last_err = e; _settle(cid, unknown=repr(e)); break
        u = out.get("usageMetadata", {})
        usd = (u.get("promptTokenCount", 0) * JUDGE_PRICE["input"]
               + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * JUDGE_PRICE["output"]) / 1e6
        _settle(cid, usd)
        cand = out.get("candidates", [{}])[0]
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": cid, "bucket": "judge", "tag": tag, "role": "judge",
               "model": JUDGE_MODEL, "usd": round(usd, 6), "secs": round(time.time() - t0, 1), "finish": cand.get("finishReason"),
               "in": u.get("promptTokenCount"), "out": u.get("candidatesTokenCount"), "thoughts": u.get("thoughtsTokenCount")}
        with open(CALLS, "a") as f:
            f.write(json.dumps(rec) + "\n")
        break
    if out is None:
        raise last_err
    cand = out.get("candidates", [{}])[0]
    if cand.get("finishReason") != "STOP":
        raise JudgeOutputError(f"{tag}: answer not complete ({rec})")
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    try:
        return json.loads(text), rec
    except ValueError as e:
        raise JudgeOutputError(f"{tag}: output is not JSON: {e}") from e


def status():
    with _Ledger() as d:
        return {"caps": d["caps"], "spent": {b: round(v, 4) for b, v in d["spent"].items()},
                "held": {b: round(_held(d, b), 4) for b in d["caps"]}, "pending": len(d["pending"]),
                "unreconciled": len(d["unreconciled"]), "calls": d["calls"]}


def main():
    ap = argparse.ArgumentParser(description="V10 ledger status and reconciliation")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--reconcile", nargs="+", metavar="ID", help="pending/unreconciled ids to settle")
    ap.add_argument("--usd", type=float, help="the real total cost of those ids, checked in the Console")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    if a.reconcile:
        if a.usd is None or not math.isfinite(a.usd) or a.usd < 0:
            sys.exit("--reconcile needs --usd: the real cost checked in the Console")
        with _Ledger() as d:
            known = set(d["pending"]) | set(d["unreconciled"])
            unknown = [i for i in a.reconcile if i not in known]
            if unknown:
                raise SystemExit(f"nothing changed: unknown ids {unknown}")
            items = {i: (d["pending"].pop(i) if i in d["pending"] else d["unreconciled"].pop(i)) for i in a.reconcile}
            buckets = {x["bucket"] for x in items.values()}
            if len(buckets) != 1:
                raise SystemExit("nothing changed: reconcile one bucket at a time")
            d["spent"][buckets.pop()] += a.usd
            d["reconciled"].append({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "ids": list(items), "usd": a.usd,
                                    "note": a.note, "worst_held": round(sum(x["worst"] for x in items.values()), 4)})
    print(json.dumps(status(), indent=1))


if __name__ == "__main__":
    main()
