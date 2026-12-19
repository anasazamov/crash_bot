import urllib.request, re, sys, threading

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")

entries = []
for src in ["https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"]:
    try:
        raw = fetch(src)
        es = [l.strip() for l in raw.splitlines() if re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", l.strip())]
        print(src.split("/")[-2], len(es))
        entries += es
    except Exception as e:
        print("LIST FAIL", src, e)

entries = list(dict.fromkeys(entries))
print("TOTAL", len(entries))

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

# test first 12 in parallel
picks = entries[:12]
ts = [threading.Thread(target=test, args=(p,)) for p in picks]
for t in ts: t.start()
for t in ts: t.join(timeout=25)

good = [p for p, (c, s, m) in results.items() if c == 200 and s > 50000 and m]
print("WORKING:", good if good else "none")