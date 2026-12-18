"""Control: is the cloudflare-ech.com RST SNI-based (ISP) or IP/Cloudflare-based?

Test the ECH cover SNI against 1.1.1.1 (Cloudflare DNS, never blocked) and a
couple of other Cloudflare edges, plus known-good control SNIs.
"""
import socket
import ssl
import time

TARGETS = [
    ("1.1.1.1", "one.one.one.one"),   # control: definitely OK
    ("1.1.1.1", "cloudflare-ech.com"),
    ("1.1.1.1", "mm.1xbet.com"),
    ("104.16.0.0", "cloudflare-ech.com"),
    ("104.18.41.64", "cloudflare-ech.com"),
]
TIMEOUT = 10


def probe(ip, sni):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    t0 = time.monotonic()
    try:
        raw = socket.create_connection((ip, 443), timeout=TIMEOUT)
    except OSError as exc:
        return f"CONNECT-FAIL {type(exc).__name__} {int((time.monotonic()-t0)*1000)}ms"
    try:
        tls = ctx.wrap_socket(raw, server_hostname=sni)
        dt = int((time.monotonic() - t0) * 1000)
        v = tls.version()
        tls.close()
        return f"OK {v} {dt}ms"
    except OSError as exc:
        dt = int((time.monotonic() - t0) * 1000)
        return f"{type(exc).__name__} {dt}ms"
    finally:
        try:
            raw.close()
        except OSError:
            pass


for ip, sni in TARGETS:
    print(f"{ip:>15}  SNI={sni:<22} -> {probe(ip, sni)}")