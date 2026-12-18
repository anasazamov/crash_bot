"""Control probes: is handshake_failure from Cloudflare rejecting unknown SNI,
or does a known-good Cloudflare SNI + foreign Host route correctly?"""
import socket
import ssl

PINNED = "104.18.41.64"
TIMEOUT = 12


def probe(sni, host_header, label):
    print(f"\n=== {label}: SNI={sni!r} Host={host_header!r} ===")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        raw = socket.create_connection((PINNED, 443), timeout=TIMEOUT)
        tls = ctx.wrap_socket(raw, server_hostname=sni)
    except OSError as exc:
        print(f"  FAIL: {exc!r}")
        return
    try:
        print(f"  TLS OK, peer cert CN check: cipher={tls.cipher()[0]}, version={tls.version()}")
        req = (
            f"GET / HTTP/1.1\r\nHost: {host_header}\r\nUser-Agent: Mozilla/5.0\r\n"
            f"Accept: text/html\r\nConnection: close\r\n\r\n"
        )
        tls.sendall(req.encode())
        chunks = []
        while True:
            try:
                data = tls.recv(65536)
            except (OSError, ssl.SSLError) as exc:
                print(f"  RECV-FAIL: {exc!r}")
                break
            if not data:
                break
            chunks.append(data)
        blob = b"".join(chunks)
        head, _, body = blob.partition(b"\r\n\r\n")
        print(f"  STATUS: {head.split(b'\r\n')[0].decode(errors='replace')}")
        low = body.lower().decode(errors="replace")
        tag = "INTERSTITIAL" if ("taqiqlangan" in low or "ogohlantirish" in low) else ("REAL?" if len(body) > 2000 else "OTHER")
        print(f"  VERDICT: {tag} ({len(body)}b)  BODY[:150]: {body[:150]!r}")
    finally:
        try:
            tls.close()
        except OSError:
            pass


probe("gamscdn.com", "gamscdn.com", "[ctrl1] known-good SNI + own Host")
probe("gamscdn.com", "1xbet.com", "[ctrl2] gamscdn SNI + 1xbet Host")
probe("www.sni.com", "gamscdn.com", "[ctrl3] sni.com SNI + gamscdn Host")