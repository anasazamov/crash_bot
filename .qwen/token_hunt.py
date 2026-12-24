import json, re, base64, os
ROOT = r"D:/Crash Bot/crash_bot"
QWEN = ROOT + "/.qwen"
HAR = ROOT + "/HTTPToolkit_2026-12-22_16-00.har"
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
try:
    import requests
    def post(rt):
        return requests.post(URL, json={"RefreshToken": rt, "Language": "uz_UZ"}, timeout=15).json()
except ImportError:
    from urllib.request import Request, urlopen
    def post(rt):
        req = Request(URL, data=json.dumps({"RefreshToken": rt}).encode(), headers={"Content-Type": "application/json"})
        return json.loads(urlopen(req, timeout=15).read().decode())
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_.-]+")
cands = []
if os.path.exists(HAR):
    try:
        har = json.load(open(HAR, encoding="utf-8", errors="replace"))
        for i, e in enumerate(har.get("log", {}).get("entries", [])):
            resp = (e.get("response") or {})
            c = (resp.get("content") or {})
            txt = c.get("text")
            blob = ""
            if isinstance(txt, str) and txt:
                blob = txt
                if c.get("encoding") == "base64":
                    try:
                        blob += base64.b64decode(txt).decode("utf-8", "replace")
                    except Exception:
                        pass
            if "RefreshToken" not in blob:
                continue
            url = ((e.get("request") or {}).get("url") or "")
            tag = ("HAR%d" % i) + ("-raw" if "RefreshToken" in url else "")
            for m in re.finditer(r'\{"Token":"(eyJ[^"]+)","RefreshToken":"(eyJ[^"]+)"\}', blob.replace(" ", "")):
                cands.append((m.group(2), m.group(1), tag))
            for j in JWT_RE.findall(blob):
                cands.append((j, None, tag))
    except Exception as ex:
        print("HAR error:", ex)
for fn in [__import__("glob").glob(QWEN+"/*.txt")]+[__import__("glob").glob(QWEN+"/*.json")]:
    p = os.path.join(QWEN, fn)
    if os.path.exists(p):
        try:
            data = open(p, encoding="utf-8", errors="replace").read()
            for j in JWT_RE.findall(data):
                cands.append((j, None, fn))
        except Exception as ex:
            print(fn, ex)
seen = set()
uniq = []
for rt, at, src in cands:
    k = rt
    if k not in seen:
        seen.add(k)
        uniq.append((rt, at, src))
print("unique candidates:", len(uniq))
lines = ["# Token hunt report", "- unique candidates: %d" % len(uniq)]
winner = None
n = 0
for rt, athint, src in uniq:
    n += 1
    head = rt[:16]
    try:
        js = post(rt)
    except Exception as ex:
        print(head, "ERROR", ex)
        lines.append("- %s (%s): error %s" % (head, src, ex))
        continue
    val = js.get("Value") or {}
    nrt = val.get("RefreshToken")
    nat = val.get("Token")
    v = "LIVE" if js.get("Success") else "dead(%s)" % js.get("Error")
    print("%s len=%d [%s] -> %s" % (head, len(rt), src, v))
    lines.append("- %s len=%d src=%s: %s" % (head, len(rt), str(src), v))
    if js.get("Success") and nrt:
        winner = (nrt, nat, src, rt)
        break
if winner:
    nrt, nat, src, urt = winner
    open(QWEN + "/refresh_token.txt", "w", newline="").write(nrt)
    if nat:
        open(QWEN + "/access_token.txt", "w", newline="").write(nat)
    print("WINNER from", src, "| newRT head:", nrt[:16], "len:", len(nrt), "| AT:", bool(nat))
    lines += ["", "## WINNER", "- source: %s" % src,
              "- consumed RT head: %s len %d" % (urt[:16], len(urt)),
              "- new RT head: %s length %d" % (nrt[:16], len(nrt)),
              "- new AT head: %s length %d" % ((nat or "")[:16], len(nat or "")),
              "- tested before win: %d" % n]
else:
    print("NO LIVE TOKEN FOUND")
    lines += ["", "NO LIVE TOKEN FOUND", "- all %d candidates dead" % n]
open(QWEN + "/token_hunt_report.md", "w", newline="\n").write("\n".join(lines) + "\n")
print("report written")