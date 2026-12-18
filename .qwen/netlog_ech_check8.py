"""Full lifecycle of netlog source id 146 (mm.1xbet.com socket) + any ECH-status events."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

print("--- all events with source.id == 146 ---")
for e in ev:
    if e.get("source", {}).get("id") != 146:
        continue
    tname = id2name.get(e.get("type"), str(e.get("type")))
    s = json.dumps(e.get("params", {}))
    if len(s) > 300:
        s = s[:300] + "..."
    print(f"{tname}: {s}")

print("\n--- events mentioning ech_status / ECH acceptance ---")
for e in ev:
    s = json.dumps(e)
    if "ech_status" in s or " EchStatus" in s or "ech_rejected" in s or "ech_accepted" in s.lower():
        tname = id2name.get(e.get("type"), str(e.get("type")))
        print(f"{tname}: {s[:400]}")