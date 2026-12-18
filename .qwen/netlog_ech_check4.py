"""Find all netlog events mentioning 1xbet to see how the connection attempt died."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

hits = [e for e in ev if "1xbet" in json.dumps(e)]
print("events mentioning 1xbet:", len(hits))
seen = set()
for e in hits:
    tname = id2name.get(e.get("type"), str(e.get("type")))
    s = json.dumps(e)
    key = (tname, s[:120])
    if key in seen:
        continue
    seen.add(key)
    print(f"\n=== {tname} ===")
    print(s[:900])
    if len(seen) > 14:
        break