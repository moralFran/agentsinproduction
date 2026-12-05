#!/usr/bin/env python3
"""V9 egress proxy for the agent containers (DESENHO.md section 10). Python standard library only.

- HTTP CONNECT only (the CLIs speak TLS to their APIs through it; nothing is decrypted).
- Allowlist of host names; any other destination gets 403 and is logged.
- At most MAX_TUNNELS open tunnels at a time: extra connections wait in a queue (they are not refused). Claude Code
  sends its API calls over HTTP/1.1, one request per connection at a time, so this bounds its simultaneous requests.
- One JSON line per tunnel in the log: time, host, allowed, waited seconds, open seconds, bytes up and down.
Usage: proxy.py --allow host1,host2 --log /logs/proxy.jsonl [--port 3128] [--max 3]
"""
import argparse, asyncio, json, time

ap = argparse.ArgumentParser()
ap.add_argument("--allow", required=True)
ap.add_argument("--log", required=True)
ap.add_argument("--port", type=int, default=3128)
ap.add_argument("--max", type=int, default=3)
A = ap.parse_args()
ALLOW = {h.strip().lower() for h in A.allow.split(",") if h.strip()}
SEM = None


def log(**kw):
    with open(A.log, "a") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), **kw}) + "\n")


async def pipe(r, w, counter, key):
    try:
        while True:
            data = await r.read(65536)
            if not data:
                break
            counter[key] += len(data)
            w.write(data)
            await w.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        try:
            w.close()
        except Exception:
            pass


async def handle(cr, cw):
    t0 = time.time()
    try:
        head = await asyncio.wait_for(cr.readuntil(b"\r\n\r\n"), 30)
    except Exception:
        cw.close(); return
    line = head.split(b"\r\n", 1)[0].decode(errors="replace")
    parts = line.split()
    if len(parts) < 2 or parts[0].upper() != "CONNECT":
        log(request=line[:200], allowed=False, reason="not CONNECT")
        cw.write(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n"); await cw.drain(); cw.close(); return
    host, _, port = parts[1].rpartition(":")
    host = host.strip("[]").lower()
    if host not in ALLOW:
        log(host=host, port=port, allowed=False)
        cw.write(b"HTTP/1.1 403 Forbidden\r\n\r\n"); await cw.drain(); cw.close(); return
    async with SEM:
        waited = time.time() - t0
        try:
            ur, uw = await asyncio.wait_for(asyncio.open_connection(host, int(port or 443)), 30)
        except Exception as e:
            log(host=host, port=port, allowed=True, error=repr(e)[:200])
            cw.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n"); await cw.drain(); cw.close(); return
        cw.write(b"HTTP/1.1 200 Connection Established\r\n\r\n"); await cw.drain()
        n = {"up": 0, "down": 0}
        t1 = time.time()
        await asyncio.gather(pipe(cr, uw, n, "up"), pipe(ur, cw, n, "down"))
        log(host=host, port=port, allowed=True, waited=round(waited, 2), open=round(time.time() - t1, 2), **n)


async def main():
    global SEM
    SEM = asyncio.Semaphore(A.max)
    server = await asyncio.start_server(handle, "0.0.0.0", A.port)
    log(event="start", allow=sorted(ALLOW), max=A.max)
    async with server:
        await server.serve_forever()


asyncio.run(main())
