import socket, ssl, sys, urllib.request

results = []
for host in ("1xbet.com", "mm.1xbet.com"):
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET6, socket.SOCK_STREAM)
        addrs = sorted({i[4][0] for i in infos})
        results.append(f"{host} AAAA: {addrs}")
    except Exception as e:
        results.append(f"{host} AAAA resolve FAILED: {e!r}")
        addrs = []
    for addr in addrs[:2]:
        # raw TLS over IPv6
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((addr, 443), timeout=10) as raw:
                s = ctx.wrap_socket(raw, server_hostname="1xbet.com")
                cert = s.getpeercert()
                results.append(f"TLS {host} [{addr}]: OK, peer={cert.get('subject')}")
                s.close()
        except Exception as e:
            results.append(f"TLS {host} [{addr}]: FAIL {e!r}")
        # HTTPS GET
        try:
            req = urllib.request.Request("https://1xbet.com/", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                body = r.read()
            markers = [m for m in ("crash", "1xbet", "rocket") if m.encode() in body.lower()]
            results.append(f"HTTPS GET via system resolve: status={r.status} len={len(body)} markers={markers}")
        except Exception as e:
            results.append(f"HTTPS GET: FAIL {e!r}")
        break

out = "\n".join(results)
print(out)
with open(r"D:\Crash Bot\crash_bot\.qwen\ipv6_probe.txt", "w", encoding="utf-8") as f:
    f.write(out + "\n")