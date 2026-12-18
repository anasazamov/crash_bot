"""Decisive probes: does Cloudflare route by Host header under a foreign-but-valid SNI?
Also: is the apex 1xbet.com blocked on port 80 (only *.subdomain is)?"""
import socket
import ssl

CF_IP = "104.18.41.64"
TIMEOUT = 12


def tls_probe(sni, host_header, label):
    print(f"\n=== {label}: SNI={sni!r} Host={host_header!r} (443) ===")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        raw = socket.create_connection((CF_IP, 443), timeout=TIMEOUT)
        tls = ctx.wrap_socket(raw, server_hostname=sni)
    except OSError as exc:
        print(f"  FAIL: {exc!r}")
        return
    try:
        req = (f"GET /en/games/crash HTTP/1.1\r\nHost: {host_header}\r\n"
               f"User-Agent: Mozilla/5.0\r\nAccept: text/html\r\nConnection: close\r\n\r\n")
        tls.sendall(req.encode())
        chunks = []
        while True:
            try:
                d = tls.recv(65536)
            except (OSError, ssl.SSLError) as exc:
                print(f"  RECV-FAIL: {exc!r}"); break
            if not d: break
            chunks.append(d)
        blob = b"".join(chunks)
        head, _, body = blob.partition(b"\r\n\r\n")
        status = head.split(b"\r\n")[0].decode(errors="replace")
        low = body.lower().decode(errors="replace")
        tag = "INTERSTITIAL" if ("taqiqlangan" in low or "ogohlantirish" in low) else ("REAL?" if len(body) > 2000 else "OTHER")
        print(f"  STATUS: {status}  VERDICT: {tag} ({len(body)}b)")
        print(f"  BODY[:200]: {body[:200]!r}")
    finally:
        try: tls.close()
        except OSError: pass


def plain_probe(host_header, label):
    print(f"\n=== {label}: port 80 Host={host_header!r} ===")
    try:
        s = socket.create_connection((CF_IP, 80), timeout=TIMEOUT)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}"); return
    try:
        req = (f"GET /en/games/crash HTTP/1.1\r\nHost: {host_header}\r\n"
               f"User-Agent: Mozilla/5.0\r\nAccept: text/html\r\nConnection: close\r\n\r\n")
        s.sendall(req.encode())
        chunks = []
        while True:
            try:
                d = s.recv(65536)
            except OSError as exc:
                print(f"  RECV-FAIL: {exc!r}"); break
            if not d: break
            chunks.append(d)
        blob = b"".join(chunks)
        head, _, body = blob.partition(b"\r\n\r\n")
        status = head.split(b"\r\n")[0].decode(errors="replace")
        low = body.lower().decode(errors="replace")
        tag = "INTERSTITIAL" if ("taqiqlangan" in low or "ogohlantirish" in low) else ("REAL?" if len(body) > 2000 else "OTHER")
        print(f"  STATUS: {status}  VERDICT: {tag} ({len(body)}b)")
        print(f"  BODY[:200]: {body[:200]!r}")
    finally:
        try: s.close()
        except OSError: pass


# Decisive: foreign-but-valid Cloudflare SNI + real game Host -> does CF route by Host?
tls_probe("gamscdn.com", "mm.1xbet.com", "[e] gamscdn SNI + mm Host (crash path)")
tls_probe("gamscdn.com", "1xbet.com", "[e2] gamscdn SNI + apex Host (crash path)")
# Is the apex blocked on port 80?
plain_probe("1xbet.com", "[f] apex port 80")
plain_probe("mm.1xbet.com", "[g] mm port 80 (baseline interstitial)")