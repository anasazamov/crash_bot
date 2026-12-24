import json, base64, time, urllib.request

def exp_of(tok):
    p = tok.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p)).get("exp")

tok = open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt").read().strip()
e = exp_of(tok)
print("stored RT exp", e, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e)), "len", len(tok))
now = int(time.time())
print("exp>now+1d:", bool(e and e > now + 86400))
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
body = json.dumps({"RefreshToken": tok, "Language": "uz_UZ"}).encode()
req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
try:
    j = json.loads(urllib.request.urlopen(req, timeout=25).read().decode())
except Exception as ex:
    print("REQUEST ERROR:", ex)
    raise SystemExit
ok = j.get("Success")
v = j.get("Value") or {}
print("Success", ok, "| AT", (v.get("Token") or "")[:60])
if ok and v.get("RefreshToken"):
    nrt = v["RefreshToken"]
    open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(nrt)
    ne = exp_of(nrt)
    print("SAVED new RT exp ISO", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ne)) if ne else "?", "len", len(nrt))
else:
    print("NOT SUCCESS:", json.dumps(j)[:200])