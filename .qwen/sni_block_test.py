"""Raw-socket SNI block test: does the ISP RST a ClientHello with SNI=cloudflare-ech.com?

Connects to the Cloudflare edge IP with different server_hostname (SNI) values and
reports whether the TLS handshake is RST or completes. This isolates whether the
ISP block is name-specific (*.1xbet.com) or also hits the ECH cover name.
"""
from __future__ import annotations

import socket
import ssl

CF_IP = "104.18.41.64"
SNIS = [
    "mm.1xbet.com",      # expect RST (known block)
    "1xbet.com",         # expect RST
    "cloudflare-ech.com",# THE QUESTION: is the ECH cover blocked?
    "gamscdn.com",       # known-good control (same CF, not blocked)
    "www.cloudflare.com",# control
]


def test_sni(sni: str) -> str:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((CF_IP, 443), timeout=10) as raw:
            with ctx.wrap_socket(raw, server_hostname=sni) as tls:
                return f"OK  (cipher={tls.cipher()[0]})"
    except ConnectionResetError as exc:
        return f"RST ({exc})"
    except ssl.SSLError as exc:
        return f"SSLError ({exc})"
    except OSError as exc:
        return f"OSError ({exc})"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__} ({exc})"


def main() -> None:
    print(f"Target IP: {CF_IP}:443")
    for sni in SNIS:
        print(f"  SNI={sni:24s} -> {test_sni(sni)}")


if __name__ == "__main__":
    main()