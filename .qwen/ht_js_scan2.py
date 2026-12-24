import urllib.request, gzip, re

def get(path):
    req = urllib.request.Request("http://127.0.0.1:8000" + path)
    req.add_header("Accept-Encoding", "gzip")
    with urllib.request.urlopen(req, timeout=10) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return b.decode("utf-8", "ignore")

js = get("/_app/immutable/chunks/Dw-agnaG.js")
# find Qce definition
i = js.find("Qce=")
while i != -1:
    print("Qce def @", i, ":", js[i:i+400].replace("\n", " "))
    i = js.find("Qce=", i + 1)
    if i > 0 and js[i-1] not in " ,;(":
        continue
for kw in ["realtime", "websocket?", "/ws", "apikey", "vsn"]:
    for m in list(re.finditer(re.escape(kw), js))[:3]:
        s = max(0, m.start() - 100)
        print(kw, "=>", js[s:m.start() + 150].replace("\n", " ")[:250])