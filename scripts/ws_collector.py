"""Collect 1xbet crash rounds through the CF worker WS relay + probe hub methods.

Connects wss://crash-relay.crashbot-relay.workers.dev/r/<urlencoded mm.1xbet.com WS>,
SignalR JSON handshake + Guest call, collects rounds (f, bu, bx, ts, cashout diffs)
for up to DURATION s or MAX_ROUNDS, probes candidate bet/cashout hub methods
(send-only; acks matched at end), writes .qwen/live_rounds.json
(regime_rounds.json schema + cashout_diffs).
"""
import asyncio, json, time, urllib.parse
from datetime import datetime, timezone
import websockets

WS_URL = ("wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55"
          "&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5")
WORKER = "wss://crash-relay.crashbot-relay.workers.dev/r/" + urllib.parse.quote(WS_URL, safe="")
OUT = r"D:\Crash Bot\crash_bot\.qwen\live_rounds.json"
DETAIL = r"D:\Crash Bot\crash_bot\.qwen\ws_collector.txt"
DURATION = 170
MAX_ROUNDS = 20

def ts_str(v):
    if isinstance(v, (int, float)) and v > 1e12:
        return datetime.fromtimestamp(v / 1000, tz=timezone.utc).__str__()
    if isinstance(v, (int, float)) and v > 1e9:
        return datetime.fromtimestamp(v, tz=timezone.utc).__str__()
    return datetime.now(timezone.utc).__str__()

def grab(data, key):
    if not isinstance(data, dict):
        return None
    if key in data:
        return data[key]
    v = data.get("v")
    if isinstance(v, dict) and key in v:
        return v[key]
    return None

CANDS = [
    ("PlaceBet", [{"amount": 100, "currency": 87}]),
    ("PlaceBet", [{"activity": 30, "currency": 87, "amount": 100}]),
    ("placeBet", [{"amount": 100, "currency": 87}]),
    ("Bet", [{"amount": 100, "currency": 87}]),
    ("CashOut", [{"l": None}]),
    ("cashOut", [{"l": None}]),
    ("TakeProfit", [{"amount": 100, "currency": 87}]),
]

async def main():
    rounds, order, events, acks, log, raw = {}, [], {}, [], [], []
    inv = [0]
    guest = [False]
    probed = [False]
    probe_ids = []  # (idx, invocationId)

    ws = await websockets.connect(WORKER, origin="https://mm.1xbet.com",
                                  max_size=2**22, open_timeout=20)
    t0 = time.time()
    buf = ""

    async def send(obj):
        await ws.send(json.dumps(obj) + "\x1e")

    def new_round(l):
        return rounds.setdefault(l, {"l": l, "f": None, "bu": 0.0, "bx": 0.0,
                                     "ts": None, "cashout_diffs": []})

    def handle(m):
        if m.get("type") == 6:
            return
        tgt = m.get("target") or ("HANDSHAKE" if not m.get("type") else f"type{m.get('type')}")
        events[tgt] = events.get(tgt, 0) + 1
        if tgt == "HANDSHAKE" and not guest[0]:
            guest[0] = True
            asyncio.ensure_future(send({"arguments": [{"activity": 30, "currency": 87}],
                                        "invocationId": "0", "target": "Guest", "type": 1}))
            return
        if m.get("type") == 3:
            acks.append(m)
            return
        args = m.get("arguments")
        data = args[0] if isinstance(args, list) and args and isinstance(args[0], dict) else {}
        l = data.get("l")
        if tgt in ("OnBet", "OnCashout", "OnTops"):
            raw.append(f"{tgt}: {json.dumps(data)[:400]}")
        for k in ("bu", "bx", "fs", "kx"):
            val = grab(data, k)
            if val is not None and isinstance(l, int):
                r = new_round(l)
                if k in ("fs", "kx"):
                    r[k] = val
                elif r.get(k) in (None, 0.0):
                    r[k] = val
        if tgt == "OnBets" and isinstance(l, int) and "bid" in data:
            r = new_round(l)
            if r["bu"] == 0.0:
                r["bu"] = data["bid"]
        if tgt == "OnCashouts" and isinstance(l, int):
            r = new_round(l)
            q = data.get("q")
            if isinstance(q, list) and len(r["cashout_diffs"]) < 100:
                r["cashout_diffs"].extend(q[:20])
        if tgt == "OnStart" and isinstance(l, int):
            r = new_round(l)
            if r["ts"] is None:
                r["ts"] = ts_str(data.get("ts"))
        if tgt == "OnCrash" and isinstance(l, int):
            r = new_round(l)
            r["f"] = data.get("f")
            r["ts"] = ts_str(data.get("ts"))
            if l not in order:
                order.append(l)
            log.append(f"ROUND l={l} f={r['f']} bu={r['bu']} bx={r['bx']} ts={r['ts']}")
            if not probed[0]:
                probed[0] = True
                asyncio.ensure_future(probe_hub(l))

    async def probe_hub(round_id):
        for i, (tgt, args) in enumerate(CANDS):
            inv[0] += 1
            iid = str(inv[0])
            a = list(args)
            if isinstance(a[0], dict) and a[0].get("l") is None:
                a[0]["l"] = round_id
            probe_ids.append((i, iid))
            await send({"arguments": a, "invocationId": iid, "target": tgt, "type": 1})
            log.append(f"PROBE sent {tgt} {json.dumps(a)[:80]} id={iid}")

    def handle_raw(s):
        nonlocal buf
        buf += s
        while "\x1e" in buf:
            chunk, buf = buf.split("\x1e", 1)
            chunk = chunk.strip()
            if not chunk:
                continue
            try:
                handle(json.loads(chunk))
            except Exception as e:
                log.append(f"parse err {e}: {chunk[:100]}")

    await send({"protocol": "json", "version": 1})
    try:
        while time.time() - t0 < DURATION and len(order) < MAX_ROUNDS:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                log.append(f"RECV_ERR {type(e).__name__}: {e}")
                break
            handle_raw(msg if isinstance(msg, str) else msg.decode("utf-8", "replace"))
    finally:
        try:
            await ws.close()
        except Exception:
            pass

    # match probe acks
    probe_lines = []
    for i, iid in probe_ids:
        ack = next((a for a in acks if str(a.get("invocationId")) == iid), None)
        if ack is None:
            probe_lines.append(f"PROBE {CANDS[i][0]}#{iid}: NO ACK")
        else:
            probe_lines.append(f"PROBE {CANDS[i][0]}#{iid}: result={json.dumps(ack.get('result'))[:120]} "
                               f"error={json.dumps(ack.get('error'))[:120]}")
    for line in probe_lines:
        log.append(line)

    out = []
    for l in order:
        r = rounds[l]
        out.append({"f": r["f"], "bu": r["bu"], "bx": r["bx"], "ts": r["ts"],
                    "cashout_diffs": r["cashout_diffs"]})
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f)
    with open(DETAIL, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + f"\n\nEVENTS: {json.dumps(events)}\n\nRAW ECHOES:\n"
                + "\n".join(raw[:40]) + f"\n\nALL ROUNDS SEEN: {len(rounds)}\n")
    print(f"ROUNDS={len(out)} EVENTS={json.dumps(events)}")
    for line in probe_lines:
        print(line[:160])

asyncio.run(main())