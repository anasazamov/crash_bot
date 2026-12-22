import json
from urllib.parse import urlparse

HAR = r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har"
OUT = r"D:\Crash Bot\crash_bot\.qwen\har_report.md"

with open(HAR, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

entries = data.get("log", {}).get("entries", [])
lines = []
def p(s=""):
    lines.append(s)

p("## Part 2")
p()

# --- 1. WS entry for crash socket ---
p("### 1. WS crash socket")
ws_found = False
for e in entries:
    url = e.get("request", {}).get("url", "")
    if "s2zg0bhwgyuuin.com/games-frame/sockets/crash" in url:
        ws_found = True
        req = e.get("request", {})
        resp = e.get("response", {})
        p(f"URL: {url}")
        p(f"status: {resp.get('status')} protocol: {e.get('_protocol')} startedDateTime: {e.get('startedDateTime')}")
        p("Request headers (cap 20, values truncated to 80):")
        for h in req.get("headers", [])[:20]:
            p(f"  {h.get('name')}: {str(h.get('value',''))[:80]}")
        # response headers too, useful for handshake info
        p("Response headers:")
        for h in resp.get("headers", []):
            p(f"  {h.get('name')}: {str(h.get('value',''))[:80]}")
        wsm = e.get("_webSocketMessages") or []
        p(f"webSocketMessages count: {len(wsm)}")
        for m in wsm[:4]:
            p(f"  FIRST: type={m.get('type')} data={str(m.get('data',''))[:200]}")
        for m in wsm[-2:]:
            p(f"  LAST: type={m.get('type')} data={str(m.get('data',''))[:200]}")
        # look for negotiation-ish entries elsewhere (same host, negotiate)
        p()
if not ws_found:
    p("(no WS entry found for that URL)")
    p()

# any negotiate requests anywhere
p("Negotiation-like requests (url contains 'negotiate' or 'signalr'):")
neg = 0
for e in entries:
    url = e.get("request", {}).get("url", "")
    if "negotiate" in url.lower() or "signalr" in url.lower():
        neg += 1
        if neg <= 10:
            p(f"  {url[:150]} status={e.get('response',{}).get('status')}")
if neg == 0:
    p("  (none)")
p()

# --- 2. Domain rotation source ---
p("### 2. Domain-rotation source")
needles = ("s2zg0bhwgyuuin", "bw9iawxl")
hits = 0
for e in entries:
    resp = e.get("response", {})
    content = resp.get("content", {}) or {}
    text = content.get("text")
    if not text:
        continue
    for needle in needles:
        idx = text.find(needle)
        if idx >= 0:
            hits += 1
            if hits <= 15:
                url = e.get("request", {}).get("url", "")
                ctx = text[max(0, idx-150):idx+250].replace("\n", " ")
                p(f"HIT[{needle}] {url[:150]}")
                p(f"  ctx: {ctx}")
            break
if hits == 0:
    p("  (no response bodies contain those domains)")
p()

p("Config/rotation/domain/geo/settings request URLs:")
kw = ("config", "rotation", "domain", "geo", "settings")
found = 0
for e in entries:
    req = e.get("request", {})
    url = req.get("url", "")
    low = url.lower()
    if any(k in low for k in kw):
        found += 1
        if found <= 20:
            resp = e.get("response", {})
            text = (resp.get("content", {}) or {}).get("text") or ""
            p(f"  {url[:180]} status={resp.get('status')}")
            p(f"    body[:200]: {text[:200].replace(chr(10), ' ')}")
if found == 0:
    p("  (none)")
p()

# --- 3. HTML documents ---
p("### 3. HTML documents")
htmls = 0
for e in entries:
    resp = e.get("response", {})
    ctype = ""
    for h in resp.get("headers", []):
        if h.get("name", "").lower() == "content-type":
            ctype = h.get("value", "")
            break
    if "text/html" in ctype.lower():
        htmls += 1
        if htmls <= 15:
            url = e.get("request", {}).get("url", "")
            content = resp.get("content", {}) or {}
            size = content.get("size")
            b64 = content.get("text")
            blen = len(b64) if b64 else 0
            p(f"  {url[:180]} status={resp.get('status')} size={size} bodyChars={blen}")
if htmls == 0:
    p("  (none)")
p(f"total html docs: {htmls}")

report = "\n".join(lines)
with open(OUT, "a", encoding="utf-8") as f:
    f.write("\n" + report + "\n")

print(report[:6000])