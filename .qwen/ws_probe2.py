"""Probe: direct mm.1xbet.com WS vs via-worker variants. Compact output."""
import asyncio, json, time, urllib.parse
import websockets

WS_URL = ("wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55"
          "&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5")
W = "wss://crash-relay.crashbot-relay.workers.dev/r/"

async def trial(name, url, origin=None, listen=12):
    t0 = time.time()
    try:
        kw = dict(max_size=2**22, open_timeout=15)
        if origin:
            kw["origin"] = origin
        ws = await websockets.connect(url, **kw)
    except Exception as e:
        print(f"{name}: CONNECT_FAIL {type(e).__name__}: {str(e)[:120]}")
        return
    events = {}
    buf = ""
    try:
        if True:
            await ws.send(json.dumps({"protocol": "json", "version": 1}) + "\x1e")
            guest = False
            while time.time() - t0 < listen:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=max(0.1, listen - (time.time() - t0)))
                except asyncio.TimeoutError:
                    break
                except Exception as e:
                    print(f"{name}: RECV_ERR {type(e).__name__}: {str(e)[:100]}")
                    break
                buf += msg if isinstance(msg, str) else msg.decode("utf-8", "replace")
                while "\x1e" in buf:
                    chunk, buf = buf.split("\x1e", 1)
                    chunk = chunk.strip()
                    if not chunk:
                        continue
                    try:
                        m = json.loads(chunk)
                    except Exception:
                        continue
                    if m.get("type") == 6:
                        continue
                    tgt = m.get("target") or ("HANDSHAKE" if not m.get("type") else f"type{m.get('type')}")
                    events[tgt] = events.get(tgt, 0) + 1
                    if not guest and tgt == "HANDSHAKE":
                        await ws.send(json.dumps({"arguments": [{"activity": 30, "currency": 87}],
                                                  "invocationId": "0", "target": "Guest", "type": 1}) + "\x1e")
                        guest = True
    except Exception as e:
        print(f"{name}: ERR {type(e).__name__}: {str(e)[:100]}")
    print(f"{name}: t={time.time()-t0:.0f}s events={json.dumps(events)}")

async def main():
    import socket
    for h in ("mm.1xbet.com", "crash-relay.crashbot-relay.workers.dev"):
        try:
            print(f"DNS {h} -> {socket.getaddrinfo(h, 443)[0][4][0]}")
        except Exception as e:
            print(f"DNS {h} FAIL {e}")
    await trial("A-direct-origin", WS_URL, origin="https://mm.1xbet.com")
    await trial("B-worker-fullenc", W + urllib.parse.quote(WS_URL, safe=""), origin="https://mm.1xbet.com")
    await trial("C-worker-noorigin", W + urllib.parse.quote(WS_URL, safe=""))

asyncio.run(main())