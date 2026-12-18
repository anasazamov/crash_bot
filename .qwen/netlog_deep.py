"""Deep analysis of netlog_now.json: DoH queries for mm.1xbet.com, HTTPS RR
results, SSL_CONNECT per host with ECH flag, and the final error for 1xbet."""
import json
from collections import Counter

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_now.json", encoding="utf-8"))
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


def srcname(e):
    s = e.get("source") or {}
    return s.get("name") or ""


print("=== all events mentioning mm.1xbet.com (source or params) ===")
n = 0
for e in ev:
    s = json.dumps(e)
    if "mm.1xbet.com" not in s:
        continue
    tn = tname(e)
    params = json.dumps(e.get("params", {}))
    print(f"[{srcname(e)}] {tn}: {params[:300]}")
    n += 1
    if n >= 40:
        print("... (truncated)")
        break
print("total shown:", n)

print("\n=== HOST_RESOLVER / DNS events with query_type 65 ===")
for e in ev:
    tn = tname(e)
    if "RESOLVER" not in tn.upper() and "DNS" not in tn.upper():
        continue
    params = e.get("params", {})
    if params.get("query_type") == 65 or "65" in json.dumps(params.get("query_types", [])):
        print(f"[{srcname(e)}] {tn}: {json.dumps(params)[:300]}")

print("\n=== SSL_CONNECT summary (host from source, ECH flag) ===")
c = Counter()
for e in ev:
    if tname(e) != "SSL_CONNECT":
        continue
    p = e.get("params", {})
    c[(srcname(e), p.get("encrypted_client_hello"), p.get("next_proto"))] += 1
for k, v in c.most_common(30):
    print(f"{v:3d}  host={k[0]!r} ech={k[1]} proto={k[2]}")

print("\n=== URL_REQUEST / transaction errors for mm.1xbet.com ===")
for e in ev:
    tn = tname(e)
    if "URL_REQUEST" not in tn.upper():
        continue
    s = json.dumps(e)
    if "mm.1xbet.com" in s and ("ERROR" in tn.upper() or "FAILED" in tn.upper() or "REDIRECT" in tn.upper()):
        print(f"{tn}: {json.dumps(e.get('params', {}))[:300]}")