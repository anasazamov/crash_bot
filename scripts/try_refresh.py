import json, re, sys, urllib.request, urllib.error, base64

SRC = r"D:\Crash Bot\crash_bot\.qwen\disk_jwts.txt"
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
RT_OUT = r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt"
SESS_OUT = r"D:\Crash Bot\crash_bot\.qwen\direct_session.json"

def b64url(s):
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)

jwt_re = re.compile(r"eyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")
toks = []
with open(SRC, encoding="utf-8", errors="ignore") as f:
    for line in f:
        for m in jwt_re.findall(line):
            if m not in toks:
                toks.append(m)

print(f"[+] {len(toks)} unique JWT topildi")
for t in toks:
    try:
        payload = json.loads(b64url(t.split(".")[1]))
        print(f"    claims: {json.dumps(payload)[:160]}")
    except Exception as e:
        print(f"    decode err: {e}")

working = None
for i, t in enumerate(toks):
    body = json.dumps({"RefreshToken": t, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "okhttp/4.12.0",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read().decode(errors="ignore")
            print(f"[{i}] HTTP {r.status}: {data[:300]}")
            try:
                j = json.loads(data)
            except Exception:
                j = None
            if j and (j.get("AccessToken") or j.get("Token") or (isinstance(j, dict) and j.get("data"))):
                working = (t, j)
                break
    except urllib.error.HTTPError as e:
        print(f"[{i}] HTTP {e.code}: {e.read().decode(errors='ignore')[:300]}")
    except Exception as e:
        print(f"[{i}] ERR: {e}")

if working:
    t, j = working
    data = j.get("data", j)
    new_rt = data.get("RefreshToken") or data.get("refreshToken")
    new_at = data.get("AccessToken") or data.get("Token") or data.get("accessToken")
    print(f"[+] ISHLADI. new RT: {str(new_rt)[:40]}...")
    if new_rt:
        open(RT_OUT, "w", encoding="utf-8").write(new_rt)
    try:
        sess = json.load(open(SESS_OUT, encoding="utf-8"))
    except Exception:
        sess = {}
    if new_rt: sess["refresh_token"] = new_rt
    if new_at: sess["access_token"] = new_at
    json.dump(sess, open(SESS_OUT, "w", encoding="utf-8"), indent=2)
    print("[+] Saqlandi.")
    sys.exit(0)
else:
    print("[-] Hech biri ishlamadi.")
    sys.exit(1)
