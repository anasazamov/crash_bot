"""Local TLS-terminating proxy for mm.1xbet.com (network workaround).

This machine's ISP (uzpak.uz) blocks `*.1xbet.com`:
  - :443  TLS ClientHello whose SNI ends in `.1xbet.com` is RST (case- and
          trailing-dot-insensitive). gamscdn.com on the same Cloudflare IP is fine.
  - :80   plaintext HTTP with `Host: *.1xbet.com` returns a ~267-byte
          "Taqiqlangan" interstitial (iframe to ogohlantirish.uz) instead of the page.

This proxy listens on 127.0.0.1:443 with a self-signed cert and forwards to
http://<upstream-host>:<upstream-port> (pinned Cloudflare IP), including
WebSocket upgrade tunneling. Chrome is pointed at it with
`--host-resolver-rules=MAP mm.1xbet.com 127.0.0.1 --ignore-certificate-errors`.

NOTE (2026-12-18 bypass experiment, see .qwen/bypass_*.py): no SNI/Host trick
recovers the real page from THIS network. The ISP blocks exactly the identifier
Cloudflare needs to route: real SNI -> RST; fake/absent SNI -> Cloudflare
handshake_failure or 403 (it routes by SNI->zone, not by Host alone). The only
remaining bypass is true ECH (1xbet.com publishes an ECH config, cover
`cloudflare-ech.com`), which Python's ssl cannot send. So this proxy only
returns real content from an unblocked network; on this network the upstream
:80 leg still hits the Host interstitial.

Usage (with Chrome):
  --host-resolver-rules=MAP mm.1xbet.com 127.0.0.1 --ignore-certificate-errors
"""

from __future__ import annotations

import argparse
import datetime
import socket
import ssl
import threading
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

HERE = Path(__file__).resolve().parent
CERT_PATH = HERE / "proxy_cert.pem"
KEY_PATH = HERE / "proxy_key.pem"
UPSTREAM_IP = "104.18.41.64"
UPSTREAM_PORT = 80
HOSTNAME = "mm.1xbet.com"
LISTEN = ("127.0.0.1", 443)


def ensure_cert() -> None:
    if CERT_PATH.exists() and KEY_PATH.exists():
        return
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOSTNAME)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(HOSTNAME), x509.DNSName("*.1xbet.com")]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    KEY_PATH.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    print(f"generated self-signed cert: {CERT_PATH}", flush=True)


def read_headers(sock) -> tuple[bytes | None, bytes]:
    """Read up to the header terminator one byte at a time (no buffering)."""

    data = b""
    while b"\r\n\r\n" not in data:
        try:
            chunk = sock.recv(1)
        except OSError:
            return None, b""
        if not chunk:
            return None, b""
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    return head, rest


def pump(src, dst) -> None:
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle(conn: socket.socket, ctx: ssl.SSLContext) -> None:
    up: socket.socket | None = None
    tls: ssl.SSLSocket | None = None
    try:
        tls = ctx.wrap_socket(conn, server_side=True)
        head, rest = read_headers(tls)
        if head is None:
            return
        lines = head.split(b"\r\n")
        request_line = lines[0]
        headers: dict[bytes, bytes] = {}
        for line in lines[1:]:
            if b":" in line:
                key, value = line.split(b":", 1)
                headers[key.strip().lower()] = value.strip()
        is_upgrade = headers.get(b"upgrade", b"").lower() == b"websocket"

        up = socket.create_connection((UPSTREAM_IP, UPSTREAM_PORT), timeout=30)
        forwarded = [request_line]
        for line in lines[1:]:
            name = line.split(b":", 1)[0].strip().lower()
            if name == b"connection":
                continue
            if name == b"host":
                forwarded.append(b"Host: " + HOSTNAME.encode())
                continue
            forwarded.append(line)
        forwarded.append(b"Connection: Upgrade" if is_upgrade else b"Connection: close")
        up.sendall(b"\r\n".join(forwarded) + b"\r\n\r\n" + rest)

        resp_head, resp_rest = read_headers(up)
        if resp_head is None:
            return
        tls.sendall(resp_head + b"\r\n\r\n" + resp_rest)

        if is_upgrade:
            threads = [
                threading.Thread(target=pump, args=(up, tls), daemon=True),
                threading.Thread(target=pump, args=(tls, up), daemon=True),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        else:
            while True:
                data = up.recv(65536)
                if not data:
                    break
                tls.sendall(data)
    except (ConnectionResetError, ssl.SSLError, OSError, ValueError):
        pass
    finally:
        for sock in (tls, up):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass


def main() -> None:
    global UPSTREAM_IP, UPSTREAM_PORT, HOSTNAME, LISTEN
    parser = argparse.ArgumentParser(
        description="Local TLS-terminating proxy for ISP-blocked *.1xbet.com"
    )
    parser.add_argument("--listen-host", default="127.0.0.1")
    parser.add_argument("--listen-port", type=int, default=443)
    parser.add_argument("--upstream-ip", default=UPSTREAM_IP, help="pinned Cloudflare edge IP")
    parser.add_argument("--upstream-port", type=int, default=UPSTREAM_PORT)
    parser.add_argument("--upstream-host", default=HOSTNAME, help="Host header sent upstream")
    args = parser.parse_args()
    UPSTREAM_IP = args.upstream_ip
    UPSTREAM_PORT = args.upstream_port
    HOSTNAME = args.upstream_host
    LISTEN = (args.listen_host, args.listen_port)

    ensure_cert()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(CERT_PATH), str(KEY_PATH))
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(LISTEN)
    server.listen(64)
    print(
        f"proxy listening on {LISTEN[0]}:{LISTEN[1]} -> "
        f"http://{HOSTNAME}:{UPSTREAM_PORT} (pinned {UPSTREAM_IP})",
        flush=True,
    )
    while True:
        conn, _ = server.accept()
        threading.Thread(target=handle, args=(conn, ctx), daemon=True).start()


if __name__ == "__main__":
    main()