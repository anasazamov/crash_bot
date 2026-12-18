"""Find the TCP SSL_CONNECT for mm.1xbet.com and its ECH flag; also dump the
QUIC session result and any ECH reject/accept events with full source objects."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_tcp.json", encoding="utf-8"))
ev = d["events"]
const = d.get("constants", {})
let = const.get("logEventTypes") or {}
id2name = {}
if isinstance(let, dict):
    for k, v in let.items():
        try:
            id2name[int(v)] = k
        except (ValueError, TypeError):
            pass


def tname(e):
    t = e.get("type")
    return id2name.get(t, str(t)) if isinstance(t, int) else str(t)


print("=== raw SSL_CONNECT events (full, first 6) ===")
n = 0
for e in ev:
    if tname(e) == "SSL_CONNECT":
        print(json.dumps(e)[:600])
        n += 1
        if n >= 6:
            break

print("\n=== events whose source.name mentions 1xbet ===")
for e in ev:
    s = e.get("source") or {}
    nm = json.dumps(s)
    if "1xbet" in nm:
        print(f"source={nm[:120]} | {tname(e)}: {json.dumps(e.get('params',{}))[:200]}")

print("\n=== QUIC session / stream events for 1xbet (full) ===")
for e in ev:
    s = json.dumps(e)
    if "mm.1xbet.com" not in s:
        continue
    tn = tname(e)
    if "QUIC" in tn.upper() or "SSL" in tn.upper() or "ECH" in tn.upper() or "ALPN" in tn.upper():
        print(f"{tn}: {json.dumps(e.get('params',{}))[:400]}")

print("\n=== any event with 'ech' status/reject/accept ===")
for e in ev:
    s = json.dumps(e).lower()
    if "ech_status" in s or "ech_reject" in s or "ech_accept" in s or "encrypted_client_hello\": true" in s:
        print(f"{tname(e)}: {json.dumps(e.get('params',{}))[:300]}")