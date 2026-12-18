"""Trace DNS transactions for mm.1xbet.com by source id to see how they ended."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

# Source ids 63-75 cover the mm.1xbet.com resolution attempt.
for e in ev:
    sid = e.get("source", {}).get("id")
    if sid is None or not (63 <= sid <= 80):
        continue
    tname = id2name.get(e.get("type"), str(e.get("type")))
    s = json.dumps(e)
    if len(s) > 700:
        s = s[:700] + "...TRUNC"
    print(f"[src {sid}] {tname}: {s}")