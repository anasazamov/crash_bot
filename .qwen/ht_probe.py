import urllib.request, json, re, gzip

def get(path, accept=None):
    req = urllib.request.Request("http://127.0.0.1:8000" + path)
    req.add_header("Accept-Encoding", "gzip")
    if accept:
        req.add_header("Accept", accept)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return r.status, r.headers.get("Content-Type"), body
    except Exception as e:
        code = getattr(e, "code", None)
        body = e.read() if hasattr(e, "read") else b""
        if e.headers and e.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return code, "err", body

# root page
s, ct, b = get("/", "text/html")
print("root", s, ct, len(b))
html = b.decode("utf-8", "ignore")
print(re.findall(r'(?:src|href)="([^"]+)"', html)[:10])

# probe candidate endpoints
for p in ["/api", "/api/", "/sources", "/api/sources", "/api/har", "/har",
          "/api/entries", "/api/state", "/api/status", "/api/interactions",
          "/api/har/download", "/api/export/har"]:
    s, ct, b = get(p)
    snippet = b[:120].decode("utf-8", "ignore").replace("\n", " ")
    print(p, s, ct, len(b), snippet)