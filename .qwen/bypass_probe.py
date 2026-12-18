"""Bounded bypass experiment: SNI/Host combinations against 1xbet on :443.

For each (SNI, Host) combo we open one TLS connection, send GET /, and classify
the reply as RESET / INTERSTITIAL / REAL / other. ~8 requests total.
"""
import socket
import ssl
import sys

PINNED = "104.18.41.64"  # known-good Cloudflare edge for mm.1xbet.com
TIMEOUT = 12


def resolve(host):
    try:
        socket.setdefaulttimeout(TIMEOUT)
        return socket.gethostbyname(host)
    except OSError as exc:
        print(f"  DNS {host} failed ({exc}); using pinned {PINNED}")
        return PINNED


def classify(status, body):
    low = body.lower()
    if "taqiqlangan" in low or "ogohlantirish.uz" in low:
        return "INTERSTITIAL"
    if status == 200 and len(body) > 2000:
        return "REAL?"
    return f"OTHER({status},{len(body)}b)"


def probe(sni, host_header, ip, label):
    print(f"\n=== {label}: SNI={sni!r} Host={host_header!r} -> {ip}:443 ===")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        raw = socket.create_connection((ip, 443), timeout=TIMEOUT)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}")
        return
    try:
        tls = ctx.wrap_socket(raw, server_hostname=sni)  # sni=None -> no SNI ext
    except OSError as exc:
        print(f"  TLS-FAIL (reset/handshake): {exc!r}")
        return
    try:
        req = (
            f"GET / HTTP/1.1\r\n"
            f"Host: {host_header}\r\n"
            f"User-Agent: Mozilla/5.0\r\n"
            f"Accept: text/html\r\n"
            f"Connection: close\r\n\r\n"
        )
        tls.sendall(req.encode())
        chunks = []
        while True:
            try:
                data = tls.recv(65536)
            except (OSError, ssl.SSLError) as exc:
                print(f"  RECV-FAIL mid-stream: {exc!r}")
                break
            if not data:
                break
            chunks.append(data)
        blob = b"".join(chunks)
        head, _, body = blob.partition(b"\r\n\r\n")
        status_line = head.split(b"\r\n")[0].decode(errors="replace")
        status = 0
        parts = status_line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            status = int(parts[1])
        verdict = classify(status, body)
        print(f"  STATUS: {status_line}")
        print(f"  VERDICT: {verdict}  (body {len(body)} bytes)")
        print(f"  BODY[:200]: {body[:200]!r}")
    finally:
        try:
            tls.close()
        except OSError:
            pass


def main():
    ip_apex = resolve("1xbet.com")
    ip_mm = resolve("mm.1xbet.com")
    print(f"resolved 1xbet.com -> {ip_apex}; mm.1xbet.com -> {ip_mm}")

    combos = [
        ("a", "1xbet.com", "1xbet.com", ip_apex, "real SNI + real Host"),
        ("b", "www.sni.com", "1xbet.com", ip_apex, "fake SNI + real Host"),
        ("c", "1xbet.com", "example.com", ip_apex, "real SNI + fake Host"),
        ("d", None, "1xbet.com", ip_apex, "no SNI + real Host"),
    ]
    for tag, sni, host, ip, desc in combos:
        probe(sni, host, ip, f"[{tag}] {desc}")

    # Repeat the most promising for the WS host mm.1xbet.com
    print("\n\n########## WS host mm.1xbet.com ##########")
    probe("mm.1xbet.com", "mm.1xbet.com", ip_mm, "[a-mm] real SNI + real Host")
    probe(None, "mm.1xbet.com", ip_mm, "[d-mm] no SNI + real Host")
    probe("www.sni.com", "mm.1xbet.com", ip_mm, "[b-mm] fake SNI + real Host")


if __name__ == "__main__":
    main()