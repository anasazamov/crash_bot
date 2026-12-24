import json, base64, urllib.request, sys

har = json.load(open(r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har", encoding="utf-8"))
entries = har["log"]["entries"]
cands = []
for e in entries:
    req, resp = e["request"], e["response"]
    if "RefreshToken" not in req["url"]:
        continue
    txt = resp.get("content", {}).get("text", "")
    try:
        j = json.loads(txt)
    except Exception:
        continue
    if j.get("Success") and j.get("Value", {}).get("RefreshToken"):
        cands.append((e.get("startedDateTime", ""), j["Value"]["RefreshToken"], j["Value"].get("Token", "")))
print("candidates:", len(cands))
if not cands:
    sys.exit(0)
cands.sort(key=lambda x: x[0])
ts, rt, at = cands[-1]
print("latest:", ts, "RT len:", len(rt))

def exp_of(tok):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get("exp")
    except Exception:
        return None

import datetime
e = exp_of(rt)
print("RT exp:", e, datetime.datetime.utcfromtimestamp(e).isoformat() if e else "")

# live test
body = json.dumps({"RefreshToken": rt, "Language": "uz_UZ"}).encode()
req = urllib.request.Request("https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken", data=body,
                             headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=15) as r:
        j = json.loads(r.read())
    print("LIVE Success:", j.get("Success"), "| msg:", j.get("Message", ""))
    if j.get("Success"):
        newrt = j["Value"]["RefreshToken"]
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(newrt)
        print("WROTE new RT len:", len(newrt), "exp:", exp_of(newrt))
    else:
        # RT stale: write HAR's RT anyway for reference
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(rt)
        print("WROTE HAR RT (unverified)")
except Exception as ex:
    print("LIVE ERROR:", ex)