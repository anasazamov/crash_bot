import json, re, base64, os, glob
Q = r"D:\Crash Bot\crash_bot"
E = Q + "\\.qwen"
U = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
try:
    import requests
    def post(rt):
        return requests.post(U, json={"RefreshToken": rt}, timeout=15).json()
except ImportError:
    from urllib.request import Request, urlopen
    def post(rt):
        d = json.dumps({"RefreshToken": rt}).encode()
        r = Request(U, data=d, headers={"Content-Type": "application/json"})
        return json.loads(urlopen(r, timeout=15).read().decode())
RX = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_.-]+")
C = []
h = Q + "\\HTTPToolkit_2026-12-22_16-00.har"
if os.path.exists(h):
    try:
        J = json.load(open(h, encoding="utf-8", errors="replace"))
        for i, e in enumerate(J.get("log", {}).get("entries", [])):
            c = (e.get("response") or {}).get("content") or {}
            t = c.get("text")
            b = ""
            if isinstance(t, str) and t:
                b = t
                if c.get("encoding") == "base64":
                    try:
                        b += base64.b64decode(t).decode("utf-8", "replace")
                    except Exception:
                        pass
            if "RefreshToken" in b:
                for x in RX.findall(b):
                    C.append((x, "HAR%d" % i))
    except Exception as ex:
        print("HAR:", ex)
for p in sorted(glob.glob(E + "\\*.txt") + glob.glob(E + "\\*.json") + glob.glob(E + "\\*.md")):
    fn = os.path.basename(p)
    if fn.startswith("token_hunt"):
        continue
    try:
        d = open(p, encoding="utf-8", errors="replace").read()
        for x in RX.findall(d):
            C.append((x, fn))
    except Exception as ex:
        print(fn, ex)
seen = set()
UQ = []
for rt, src in C:
    if rt not in seen:
        seen.add(rt)
        UQ.append((rt, src))
print("unique:", len(UQ))
L = ["# Token hunt report", "- unique candidates: %d" % len(UQ)]
W = None
n = 0
for rt, src in UQ:
    n += 1
    hd = rt[:16]
    try:
        j = post(rt)
    except Exception as ex:
        print(hd, "ERR", ex)
        L.append("- %s (%s): err %s" % (hd, src, ex))
        continue
    v = j.get("Value") or {}
    nr = v.get("RefreshToken")
    na = v.get("Token")
    ok = bool(j.get("Success"))
    print("%s len=%d [%s] -> %s" % (hd, len(rt), src, "LIVE" if ok else "dead(%s)" % j.get("Error")))
    L.append("- %s len=%d src=%s: %s" % (hd, len(rt), str(src), "LIVE" if ok else "dead(%s)" % j.get("Error")))
    if ok and nr:
        W = (nr, na, src, rt)
        break
if W:
    nr, na, src, urt = W
    open(E + "\\refresh_token.txt", "w", newline="").write(nr)
    if na:
        open(E + "\\access_token.txt", "w", newline="").write(na)
    print("WINNER", src, nr[:16], len(nr), bool(na))
    L += ["", "## WINNER", "- source: %s" % src,
          "- consumed head %s len %d" % (urt[:16], len(urt)),
          "- new RT %s len %d" % (nr[:16], len(nr)),
          "- new AT %s len %d" % ((na or "")[:16], len(na or "")),
          "- tested before win: %d" % n]
else:
    print("NO LIVE TOKEN FOUND")
    L += ["", "NO LIVE TOKEN FOUND", "- all %d dead" % n]
open(E + "\\token_hunt_report.md", "w", newline="\n").write("\n".join(L) + "\n")
print("report written")