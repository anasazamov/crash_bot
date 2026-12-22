import json, sys, io, collections
from urllib.parse import urlparse

HAR = r"D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har"
OUT = r"D:\Crash Bot\crash_bot\.qwen\har_report.md"

with open(HAR, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

log = data.get("log", {})
creator = log.get("creator", {})
entries = log.get("entries", [])

lines = []
def p(s=""):
    lines.append(s)

p("# HAR Report")
p(f"creator: {creator}")
p(f"browser: {log.get('browser')}")
p(f"total entries: {len(entries)}")
p()

hosts = collections.OrderedDict()
for e in entries:
    req = e.get("request", {})
    url = req.get("url", "")
    host = urlparse(url).hostname or "?"
    h = hosts.setdefault(host, {"count":0, "statuses":set(), "protos":set(), "ips":set()})
    h["count"] += 1
    h["statuses"].add(e.get("response", {}).get("status"))
    if e.get("_protocol"): h["protos"].add(e["_protocol"])
    if e.get("serverIPAddress"): h["ips"].add(e["serverIPAddress"])

p("## Hosts")
for host, h in hosts.items():
    ips = sorted(h["ips"])[:5]
    p(f"{host}: count={h['count']} statuses={sorted(h['statuses'])} protos={sorted(h['protos'])} ips={ips}")
p()

p("## Raw IPv4 / DNS-ish entries")
dnsish = ("dns.google", "cloudflare-dns.com", "8.8.8.8", "1.1.1.1", "dns.quad9")
for e in entries:
    url = e.get("request", {}).get("url", "")
    host = urlparse(url).hostname or ""
    if any(c.isdigit() and c=="." for c in host) and host.replace(".","").isdigit():
        p(f"RAW-IP: {url} proto={e.get('_protocol')} ip={e.get('serverIPAddress')} status={e.get('response',{}).get('status')}")
    elif any(d in host for d in dnsish):
        p(f"DNS: {url} proto={e.get('_protocol')} ip={e.get('serverIPAddress')} status={e.get('response',{}).get('status')}")
p()

p("## WebSockets")
for e in entries:
    wsm = e.get("_webSocketMessages")
    if wsm:
        url = e.get("request", {}).get("url", "")
        p(f"WS {url} msgs={len(wsm)}")
        msgs = [m.get("data","") for m in wsm]
        for m in msgs[:3]:
            p(f"  FIRST: {m[:120]}")
        for m in msgs[-3:]:
            p(f"  LAST: {m[:120]}")
p()

p("## First successful 1xbet request headers")
done = False
for e in entries:
    req = e.get("request", {}); resp = e.get("response", {})
    url = req.get("url", "")
    if "1xbet" in url and resp.get("status", 0) in (101, 200):
        hdrs = {h["name"].lower(): h["value"] for h in req.get("headers", [])}
        rhdrs = {h["name"].lower(): h["value"] for h in resp.get("headers", [])}
        p(f"URL: {url}")
        for k in ("user-agent","origin","accept","sec-websocket-protocol"):
            if k in hdrs: p(f"  req {k}: {hdrs[k][:150]}")
        for k in ("server","cf-ray","via","alt-svc","content-type"):
            if k in rhdrs: p(f"  resp {k}: {rhdrs[k][:150]}")
        cookies = [h["value"].split("=")[0] for h in resp.get("headers", []) if h["name"].lower()=="set-cookie"]
        if cookies: p(f"  set-cookie names: {cookies}")
        done = True
        break
if not done: p("(none found)")
p()

p("## Failed requests (_error or status 0)")
fails = [e for e in entries if e.get("_error") or e.get("response", {}).get("status") == 0]
p(f"count: {len(fails)}")
for e in fails[:10]:
    p(f"  {e.get('request',{}).get('url','')[:120]} err={str(e.get('_error'))[:80]}")
p()

report = "\n".join(lines)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(report)

# console: cap ~40 lines
print(report[:4000])