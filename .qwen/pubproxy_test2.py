import urllib.request, re, sys, socket

url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=8000&country=ALL&ssl=yes"
raw = urllib.request.urlopen(url, timeout=15).read().decode("utf-8", "replace")
entries = [l.strip() for l in raw.splitlines() if re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", l.strip())]
print("LIST SIZE", len(entries))

def test(p):
    try:
        px = urllib.request.ProxyHandler({"https": f"http://{p}", "http": f"http://{p}"})
        op = urllib.request.build_opener(px)
        req = urllib.request.Request("https://1xbet.com/", headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        r = op.open(req, timeout=12)
        body = r.read().lower()
        marker = any(m in body for m in [b"crash", b"1xbet", b"multiplier"])
        print(f"{p} code={r.status} size={len(body)} markers={marker}")
        if r.status == 200 and len(body) > 50000 and marker:
            return p
    except Exception as e:
        print(f"{p} FAIL {type(e).__name__}: {str(e)[:80]}")
    return None

picks = entries[:: max(1, len(entries)//10)][:10]
for p in picks:
    w = test(p)
    if w:
        print("WORKING_PROXY:", w)
        break
else:
    print("WORKING_PROXY: none")