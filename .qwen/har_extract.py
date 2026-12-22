import json, re

HAR = r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har"
har = json.load(open(HAR, encoding="utf-8"))
entries = har["log"]["entries"]

# find WS entry for /games-frame/sockets/crash
ws = None
for e in entries:
    req = e["request"]
    if "_webSocketMessages" in e and "/games-frame/sockets/crash" in req["url"]:
        ws = e
        break

out = []
if not ws:
    out.append("NO WS ENTRY FOUND")
else:
    url = ws["request"]["url"]
    m = re.search(r"access_token=([^&\s]+)", url)
    jwt = m.group(1) if m else ""
    out.append("=== (a) FULL WS URL ===")
    out.append(url)
    out.append("=== JWT ===")
    out.append(jwt if len(jwt) < 600 else jwt[:100] + "..." + jwt[-40:])

    msgs = ws["_webSocketMessages"]
    out.append(f"=== total ws frames: {len(msgs)} ===")

    def parse(msg):
        res = []
        for part in msg["data"].split("\x1e"):
            part = part.strip()
            if not part:
                continue
            try:
                res.append(json.loads(part))
            except Exception:
                pass
        return res

    # (b) client invocations
    targets = ["Bet", "CashOut", "Subscribe", "Account"]
    found = {t: False for t in targets}
    for msg in msgs:
        if msg.get("type") != "send":
            continue
        for d in parse(msg):
            if d.get("type") != 1 or "target" not in d:  # signal 1 = invocation
                continue
            t = d.get("target")
            if t in found and not found[t]:
                found[t] = True
                out.append(f"=== (b) {t} invocation ===")
                out.append(json.dumps(d.get("arguments"), ensure_ascii=False)[:500])
    for t, f in found.items():
        if not f:
            out.append(f"=== (b) {t}: NOT FOUND ===")

    # (c) server pushes OnCrash / OnStart
    seen = {"OnCrash": False, "OnStart": False}
    for msg in msgs:
        if msg.get("type") != "receive":
            continue
        for d in parse(msg):
            t = d.get("target")
            if t in seen and not seen[t]:
                seen[t] = True
                out.append(f"=== (c) server push {t} (type={d.get('type')}) ===")
                out.append(json.dumps(d, ensure_ascii=False)[:300])
    for t, f in seen.items():
        if not f:
            out.append(f"=== (c) {t}: NOT FOUND ===")

    # (d) JWT origin
    out.append("=== (d) JWT origin ===")
    if jwt:
        prefix = jwt[:40]
        hit = False
        for e in entries:
            txt = json.dumps(e.get("response", {}).get("content", {}).get("text", ""))
            if prefix in txt:
                out.append(f"FOUND in: {e['request']['method']} {e['request']['url'][:150]} status={e['response']['status']}")
                hit = True
        if not hit:
            out.append("token origin not in HAR (no response body contains first 40 chars)")
    else:
        out.append("no access_token in WS URL")

open(r"D:\Crash Bot\crash_bot\.qwen\har_extract_out.txt", "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out[:12]))
print("...written to .qwen\\har_extract_out.txt, lines:", len(out))