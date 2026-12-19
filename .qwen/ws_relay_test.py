"""Test: does 1xbet SignalR crash WS work through the CF worker prefix proxy?"""
import asyncio, json, sys, time, urllib.parse
from collections import Counter

try:
    import websockets
except ImportError:
    print("NO_WEBSOCKETS_MODULE")
    sys.exit(2)

WS_URL = ("wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55"
          "&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5")
WORKER = "wss://crash-relay.crashbot-relay.workers.dev/r/" + urllib.parse.quote(WS_URL, safe="")
DETAIL = r"D:\Crash Bot\crash_bot\.qwen\ws_relay_test.txt"
LISTEN_S = 30

async def main():
    log, events, samples = [], Counter(), {}
    t0 = time.time()
    try:
        try:
            ws = await websockets.connect(WORKER, origin="https://mm.1xbet.com",
                                          max_size=2**22, open_timeout=20)
        except TypeError:
            ws = await websockets.connect(WORKER,
                                          additional_headers={"Origin": "https://mm.1xbet.com"},
                                          max_size=2**22, open_timeout=20)
    except Exception as e:
        print(f"CONNECT_FAIL {type(e).__name__}: {e}")
        with open(DETAIL, "w", encoding="utf-8") as f:
            f.write(f"CONNECT_FAIL {type(e).__name__}: {e}\nurl={WORKER}\n")
        return

    async def pump(deadline):
        """recv+parse until deadline; returns False on fatal error."""
        nonlocal buf
        while time.time() < deadline:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=max(0.1, deadline - time.time()))
            except asyncio.TimeoutError:
                return True
            except Exception as e:
                log.append(f"RECV_ERR {type(e).__name__}: {e}")
                return False
            buf += msg if isinstance(msg, str) else msg.decode("utf-8", "replace")
            while "\x1e" in buf:
                chunk, buf = buf.split("\x1e", 1)
                chunk = chunk.strip()
                if not chunk:
                    continue
                log.append(f"RX t={time.time()-t0:.1f}s {chunk[:400]}")
                try:
                    m = json.loads(chunk)
                except Exception:
                    continue
                if m.get("type") == 6:
                    continue
                tgt = m.get("target") or ("HANDSHAKE" if not m.get("type") else f"type{m.get('type')}")
                events[tgt] += 1
                if tgt not in samples:
                    samples[tgt] = chunk[:800]
        return True

    buf = ""
    try:
        log.append(f"CONNECTED t={time.time()-t0:.1f}s")
        await ws.send(json.dumps({"protocol": "json", "version": 1}) + "\x1e")
        log.append("sent handshake")
        # wait for handshake reply (max 6s), then send Guest
        await pump(min(time.time() + 6, t0 + LISTEN_S))
        await ws.send(json.dumps({"arguments": [{"activity": 30, "currency": 87}],
                                  "invocationId": "0", "target": "Guest", "type": 1}) + "\x1e")
        log.append("sent Guest call")
        await pump(t0 + LISTEN_S)
    finally:
        try:
            await ws.close()
        except Exception:
            pass
        with open(DETAIL, "w", encoding="utf-8") as f:
            f.write("\n".join(log) + "\n\nEVENTS:\n" + json.dumps(dict(events), indent=1)
                    + "\n\nSAMPLES:\n" + "\n\n".join(f"== {k} ==\n{v}" for k, v in samples.items()) + "\n")
    print(f"EVENTS: {dict(events)}")
    print(f"DETAIL -> {DETAIL}")

asyncio.run(main())