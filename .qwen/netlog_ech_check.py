"""Check the saved Chrome netlog for ECH evidence (no browser launch)."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]

# Map numeric log event type ids -> names.
let = const.get("logEventTypes") or {}
id2name = {}
if isinstance(let, dict):
    for k, v in let.items():
        try:
            id2name[int(v)] = k
        except (ValueError, TypeError):
            pass
print("logEventTypes mapped:", len(id2name))

from collections import Counter

types = Counter()
for e in ev:
    t = e.get("type")
    if isinstance(t, int):
        t = id2name.get(t, f"id{t}")
    types[str(t)] += 1
for name, n in types.most_common(40):
    print(f"{n:6d}  {name}")

# Look for SSL handshake events mentioning 1xbet and ECH.
hits = 0
for e in ev:
    t = e.get("type")
    tname = id2name.get(t, str(t)) if isinstance(t, int) else str(t)
    if "HELLO" not in tname.upper() and "SSL" not in tname.upper():
        continue
    s = json.dumps(e)
    if "1xbet" not in s:
        continue
    hits += 1
    print("\n===", tname, "===")
    print(s[:1500])
    if hits >= 6:
        break
print("\n1xbet hello events:", hits)