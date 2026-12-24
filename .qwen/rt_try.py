import json, urllib.request

lines = open(r"D:\Crash Bot\crash_bot\.qwen\rt_cands.txt").read().splitlines()
for i, rt in enumerate(lines):
    body = json.dumps({"RefreshToken": rt, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(
        "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    try:
        d = json.load(urllib.request.urlopen(req, timeout=10))
    except Exception as ex:
        print(i, "ERR", ex)
        continue
    v = d.get("Value") or {}
    print(i, "Success:", d.get("Success"), "Error:", d.get("Error"),
          "Expiry:", v.get("TokenExpiry"),
          "Token60:", (v.get("Token") or "")[:40],
          "RT60:", (v.get("RefreshToken") or "")[:40])
    if d.get("Success"):
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(v["RefreshToken"])
        print("WROTE refresh_token.txt")
        break