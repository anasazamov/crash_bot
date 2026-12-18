"""Decisive SNI-block probe: connect to a fixed IP with various SNI values.

Uses Python's ssl module (server_hostname => SNI). Reports connect/RST per SNI.
Tests against the real 1xbet Cloudflare IPs and a known-good control IP.
"""
import socket
import ssl
import sys

def probe(ip, sni, port=443, timeout=8):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((ip, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=sni) as tls:
                # force a round trip
                tls.getpeercert()
                return f"OK  sni={sni!r} ip={ip} cipher={tls.cipher()[0]}"
    except ConnectionResetError as e:
        return f"RST sni={sni!r} ip={ip} :: {e}"
    except socket.timeout:
        return f"TIMEOUT sni={sni!r} ip={ip}"
    except OSError as e:
        return f"ERR  sni={sni!r} ip={ip} :: {type(e).__name__}: {e}"
    except ssl.SSLError as e:
        return f"SSL  sni={sni!r} ip={ip} :: {e}"

targets = [
    ("104.18.41.64", "mm.1xbet.com"),
    ("104.18.41.64", "1xbet.com"),
    ("104.18.41.64", "cloudflare-ech.com"),
    ("104.18.41.64", "one.one.one.one"),
    ("172.64.146.192", "mm.1xbet.com"),
    ("1.1.1.1", "cloudflare-ech.com"),
    ("1.1.1.1", "mm.1xbet.com"),
    ("1.1.1.1", "one.one.one.one"),
]
for ip, sni in targets:
    print(probe(ip, sni), flush=True)