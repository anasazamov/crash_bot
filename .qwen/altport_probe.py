import socket, ssl, sys

IPS = ["104.18.41.64", "104.18.40.41"]
PORTS = [8443, 2053, 2083, 2087, 2096]
SNI = "1xbet.com"

def probe(ip, port):
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((ip, port), timeout=6) as s:
            with ctx.wrap_socket(s, server_hostname=SNI) as t:
                req = (f"GET / HTTP/1.1\r\nHost: {SNI}\r\n"
                       "User-Agent: Mozilla/5.0\r\nAccept: text/html\r\n"
                       "Connection: close\r\n\r\n")
                t.sendall(req.encode())
                data = b""
                while len(data) < 200000:
                    try:
                        chunk = t.recv(65536)
                    except Exception:
                        break
                    if not chunk:
                        break
                    data += chunk
                head = data[:400].decode("latin-1", "replace").split("\r\n")[0]
                low = data.lower()
                kind = "interstitial" if (b"block" in low or b"enable javascript" in low or b"cf-wrapper" in low) else "html"
                print(f"{ip}:{port} TLS_OK alpn={t.selected_alpn_protocol()!r} {head} len={len(data)} {kind}")
                return True
    except Exception as e:
        print(f"{ip}:{port} FAIL {type(e).__name__}: {e}")
        return False

found = []
for ip in IPS:
    for p in PORTS:
        if probe(ip, p):
            found.append((ip, p))
print("WORKING:", found)