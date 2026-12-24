import json, base64, time, re

HAR = r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har"
TRIED = "eyJhbGciOiJFUzI1NiIsImtpZCI6IjEiLCJ0eXAiOiJKV1QifQ.eyJzdWIiOiI1MC8xOTIwNTA4NjI3IiwicGlkIjoiMSIsImp0aSI6IjAvY2RiZGZmYjdhMzc1NGFjM2RlODJmOWYyNzA3MDU4OWNlMGU3MTQ2ZDA5MzM2YTRjYjU4MGE3MTNkZWRjMjZjOCIsImFwcCI6IjVjYWJjMjE3MTYxNDc0YmZfMiIsInNpZCI6IjAxYTI5ZDI5LTNlMjEtNzM5Mi1iOTQ1LTNlYzYzOTZjYmVlZSIsInhwaiI6IjAiLCJ4Z3IiOiIxMzU3Iiwic2NvcGUiOiJhbGwiLCJuYmYiOjE3OTc5MzYxODUsImV4cCI6MjE0NTkwNjAwMCwiaWF0IjoxNzk3OTM2MTg1fQ.XMDFwx4TRJHptvvS3FUZY5hrrIBs6NH7adBwlCHgKLs9sz3cj649MMlzvnh6Y4vYWQ7otFVcmS6tVDSOJdE4xA"

with open(HAR, "r", encoding="utf-8", errors="replace") as f:
    har = json.load(f)

now = time.time()
cands = {}
auth_hits = []
kw = re.compile(r"auth|token|register|guest|login|session", re.I)

def walk_jwt(obj, path):
    if isinstance(obj, dict):
        for k, v in obj.items():
            walk_jwt(v, path + "." + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk_jwt(v, path + "[%d]" % i)
    elif isinstance(obj, str):
        if obj.count(".") == 2 and obj.startswith("eyJ"):
            try:
                payload = obj.split(".")[1]
                payload += "=" * (-len(payload) % 4)
                claims = json.loads(base64.urlsafe_b64decode(payload))
                exp = claims.get("exp")
                if exp and exp > now + 86400 and obj != TRIED:
                    cands[obj] = (path, exp, claims.get("iat"))
            except Exception:
                pass

for e in har["log"]["entries"]:
    url = e["request"]["url"]
    if kw.search(url):
        status = e["response"]["status"]
        auth_hits.append((url.split("?")[0], status))
        text = (e["response"].get("content", {}) or {}).get("text")
        if text:
            try:
                walk_jwt(json.loads(text), url.split("?")[0])
            except Exception:
                pass

print("AUTH HITS (%d):" % len(auth_hits))
for u, s in auth_hits[:20]:
    print("  %s -> %s" % (u, s))
print("CANDIDATES (exp > now+1d, not tried):")
for tok, (path, exp, iat) in sorted(cands.items(), key=lambda x: -x[1][1]):
    print("  exp=%s iat=%s path=%s len=%d" % (exp, iat, path, len(tok)))
    print("  " + tok)