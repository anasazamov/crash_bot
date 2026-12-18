"""Trace the main frame + QUIC outcome in netlog_now.json with proper event names."""
import json

PATH = r"D:\Crash Bot\crash_bot\.qwen\netlog_now.json"
doc = json.load(open(PATH, encoding="utf-8", errors="replace"))
consts = doc.get("constants", {})
events = doc.get("events", [])

# Invert logEventTypes: id -> name
id2name = {v: k for k, v in consts.get("logEventTypes", {}).items()}
# netError: name -> code ; invert to code -> name
err2name = {v: k for k, v in consts.get("netError", {}).items()}
src2name = {v: k for k, v in consts.get("logSourceType", {}).items()}


def ename(t):
    return id2name.get(t, f"?{t}")


def srcname(s):
    if isinstance(s, dict):
        return src2name.get(s.get("type"), f"?{s.get('type')}")
    return str(s)


MAIN = "mm.1xbet.com/en/games/crash"

print("===== events mentioning the main-frame URL =====")
for ev in events:
    params = ev.get("params", {})
    blob = json.dumps(params)
    if MAIN in blob:
        print(f"  {ename(ev.get('type'))} src={srcname(ev.get('source'))} :: {blob[:260]}")

print("\n===== any net error codes seen (code -> name) =====")
seen_errors = {}
for ev in events:
    params = ev.get("params", {})
    for key, val in (params.items() if isinstance(params, dict) else []):
        if isinstance(val, int) and val in err2name and val < 0:
            seen_errors.setdefault(err2name[val], 0)
            seen_errors[err2name[val]] += 1
for name, count in sorted(seen_errors.items(), key=lambda x: -x[1]):
    print(f"  {name}: {count}")

print("\n===== QUIC connection events (non-packet) =====")
for ev in events:
    name = ename(ev.get("type"))
    if "QUIC" in name and "PACKET" not in name:
        params = ev.get("params", {})
        print(f"  {name} src={srcname(ev.get('source'))} :: {json.dumps(params)[:300]}")

print("\n===== SSL_CONNECT / socket connect events =====")
for ev in events:
    name = ename(ev.get("type"))
    if name in ("SSL_CONNECT", "CLIENT_SOCKET", "SOCKET_POOL", "TCP_CONNECT",
                "SSL_ECH_CONFIG_LIST", "ALPN"):
        params = ev.get("params", {})
        print(f"  {name} :: {json.dumps(params)[:300]}")