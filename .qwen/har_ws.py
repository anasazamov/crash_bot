import json, collections, re
d = json.load(open(r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har", encoding="utf-8", errors="replace"))
c = collections.Counter()
wscount = 0
for e in d["log"]["entries"]:
    for m in e.get("_webSocketMessages", []):
        wscount += 1
        data = m.get("data", "")
        for t in re.findall(r'"target"\s*:\s*"([^"]+)"', data):
            c[t] += 1
print("total ws msgs:", wscount)
for k, v in c.most_common(30):
    print(k, v)
# also check serverIPAddress / _protocol anywhere
keys = set()
for e in d["log"]["entries"]:
    keys.update(e.keys())
print("entry keys:", sorted(keys))
# response headers of a s2zg0bhwgyuuin.com 200 to look for IP hints
for e in d["log"]["entries"]:
    if "s2zg0bhwgyuuin.com" in e["request"]["url"] and e["response"]["status"] == 200:
        hs = {h["name"]: h["value"] for h in e["response"]["headers"]}
        print("sample resp headers:", {k: v[:60] for k, v in hs.items()})
        break