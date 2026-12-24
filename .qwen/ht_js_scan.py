import urllib.request, gzip, re, json

def get(path):
    req = urllib.request.Request("http://127.0.0.1:8000" + path)
    req.add_header("Accept-Encoding", "gzip")
    with urllib.request.urlopen(req, timeout=10) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return b

html = get("/").decode("utf-8", "ignore")
urls = sorted(set(re.findall(r'(?:src|href)="(\./_app/[^"]+\.js)"', html)))
print("chunks:", len(urls))
found = []
for u in urls:
    try:
        js = get("/" + u.lstrip("./")).decode("utf-8", "ignore")
    except Exception as e:
        print(u, "ERR", e); continue
    for m in re.finditer(r'.{80}(?:WebSocket|new WebSocket|ws:|wss:|subprotocol|Sec-WebSocket).{120}', js):
        found.append((u, m.group(0).replace("\n", " ")))
for u, f in found[:15]:
    print(u, "::", f[:260])
print("total found:", len(found))