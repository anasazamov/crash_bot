"""Chronological dump of every netlog event whose params/source mention
mm.1xbet.com, plus DoH/HTTPS-RR extraction events. Usage:
  python netlog_chrono.py <netlog.json>
"""
import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else r"D:\Crash Bot\crash_bot\.qwen\netlog_tcp.json"
d = json.load(open(path, encoding="utf-8"))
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


print(f"=== chronological events mentioning mm.1xbet.com in {path} ===")
for e in ev:
    s = json.dumps(e)
    if "mm.1xbet.com" not in s:
        continue
    tn = tname(e)
    params = json.dumps(e.get("params", {}))
    # Trim very long param dumps.
    if len(params) > 260:
        params = params[:260] + "..."
    print(f"t={e.get('time')} {tn}: {params}")

print("\n=== DoH URL requests + HTTPS RR extraction (any host) ===")
for e in ev:
    tn = tname(e)
    if tn in ("DOH_URL_REQUEST", "HOST_RESOLVER_DNS_TASK_EXTRACTION_RESULTS"):
        params = e.get("params", {})
        js = json.dumps(params)
        if "1xbet" in js or "ech_config_list" in js:
            print(f"{tn}: {js[:300]}")