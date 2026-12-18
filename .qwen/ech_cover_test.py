"""Decisive ISP test with retries + timing: is the ECH cover cloudflare-ech.com
blocked by the ISP, or is the RST coming from Cloudflare?

An ISP RST is fast (local, <30ms); a Cloudflare-generated alert/RST takes a
round trip. We time each handshake and retry to rule out flakiness.
"""
import socket
import ssl
import time

IPS = ["104.18.41.64", "172.64.146.192"]
SNIS = ["mm.1xbet.com", "1xbet.com", "cloudflare-ech.com", "gamscdn.com", "www.google.com"]
TIMEOUT = 10
RETRIES = 3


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
        proto = tls.version()
        tls.close()
        return f"OK {proto} {dt}ms"
    except OSError as exc:
        dt = int((time.monotonic() - t0) * 1000)
        return f"{type(exc).__name__} {dt}ms"
    finally:
        try:
            raw.close()
        except OSError:
            pass


for ip in IPS:
    for sni in SNIS:
        results = [probe(ip, sni) for _ in range(RETRIES)]
        print(f"{ip:>15}  SNI={sni:<22} -> {results}")