import urllib.request, threading

picks = ["8.211.194.85:443", "172.104.80.244:8080", "206.135.47.109:999", "189.127.167.136:8080"]

def test(p, target, label):
    try:
        px = urllib.request.ProxyHandler({"https": f"http://{p}", "http": f"http://{p}"})
        op = urllib.request.build_opener(px)
        req = urllib.request.Request(target, headers={"User-Agent": "Mozilla/5.0"})
        r = op.open(req, timeout=10)
        body = r.read()
        print(f"{p} {label} code={r.status} size={len(body)}")
    except Exception as e:
        print(f"{p} {label} FAIL {type(e).__name__}: {str(e)[:60]}")

ts = []
for p in picks:
    ts.append(threading.Thread(target=test, args=(p, "https://example.com", "example")))
    ts.append(threading.Thread(target=test, args=(p, "https://1xbet.com", "1xbet")))
for t in ts: t.start()
for t in ts: t.join(timeout=25)