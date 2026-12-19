import urllib.request, re, subprocess, sys

url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=8000&country=ALL&ssl=yes"
try:
    raw = urllib.request.urlopen(url, timeout=15).read().decode("utf-8", "replace")
except Exception as e:
    print("LIST FAIL", e); sys.exit(1)

entries = [l.strip() for l in raw.splitlines() if re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", l.strip())]
print("LIST SIZE", len(entries))

def test(p):
    try:
        r = subprocess.run(
            ["curl", "-x", f"http://{p}", "https://1xbet.com", "-m", "12", "-s",
             "-o", r"D:\Crash Bot\crash_bot\.qwen\px.html",
             "-w", "%{http_code} %{size_download}"],
            capture_output=True, text=True, timeout=20, shell=True)
        code, size = (r.stdout.split() + ["0", "0"])[:2]
        body = open(r"D:\Crash Bot\crash_bot\.qwen\px.html", "rb").read().lower()
        marker = any(m in body for m in [b"crash", b"1xbet", b"multiplier"])
        print(f"{p} code={code} size={size} markers={marker}")
        if code == "200" and int(size) > 50000 and marker:
            return p
    except Exception as e:
        print(f"{p} FAIL {type(e).__name__}")
    return None

# spread tests across the list to hit diverse countries
picks = entries[:: max(1, len(entries)//10)][:10] if len(entries) >= 10 else entries
for p in picks:
    w = test(p)
    if w:
        print("WORKING_PROXY:", w)
        break
else:
    print("WORKING_PROXY: none")