import urllib.request, json, threading

req = urllib.request.Request(
    "https://proxylist.geonode.com/api/proxy-list?limit=20&page=1&sort_by=lastChecked&sort_type=desc&protocols=http%2Chttps",
    headers={"User-Agent": "Mozilla/5.0"})
data = json.loads(urllib.request.urlopen(req, timeout=15).read())
picks = [(d.get("ipPort") or f'{d.get("ip")}:{d.get("port")}') for d in data.get("data", [])][:20]
print("PICKS", len(picks))

results = {}
def test(p):
    try:
        px = urllib.request.ProxyHandler({"https": f"http://{p}", "http": f"http://{p}"})
        op = urllib.request.build_opener(px)
        req = urllib.request.Request("https://1xbet.com/", headers={"User-Agent": "Mozilla/5.0"})
        r = op.open(req, timeout=10)
        body = r.read().lower()
        marker = any(m in body for m in [b"crash", b"1xbet", b"multiplier"])
        results[p] = (r.status, len(body), marker)
        print(f"{p} code={r.status} size={len(body)} markers={marker}")
    except Exception as e:
        print(f"{p} FAIL {type(e).__name__}")

ts = [threading.Thread(target=test, args=(p,)) for p in picks]
for t in ts: t.start()
for t in ts: t.join(timeout=25)

good = [p for p, (c, s, m) in results.items() if c == 200 and s > 50000 and m]
print("WORKING:", good if good else "none")