"""Raw-socket ECH test: does the ISP reset a ClientHello carrying an ECH extension?

Variants against 104.18.41.64:443:
 1. SNI=mm.1xbet.com, no ECH          -> expect RST (known SNI block)
 2. SNI=gamscdn.com, no ECH           -> expect success (known-good host)
 3. SNI=cloudflare-ech.com, no ECH    -> is the cover name itself blocked?
 4. SNI=cloudflare-ech.com + ECH ext  -> the ECH bypass hypothesis
 5. SNI=mm.1xbet.com + ECH ext        -> outer real SNI + ECH (opportunistic style)
"""
from __future__ import annotations

import base64
import socket
import ssl
import struct

CF_IP = "104.18.41.64"
TIMEOUT = 10

# ECHConfigList exactly as Chrome obtained it for mm.1xbet.com (from netlog).
ECH_B64 = ("AEX+DQBBnQAgACAZ30vGA+B5e8wTHIUuTRXNletlUWb4TnfQE96lKHccfAAEAAEAAQASY2xvdWRmbGFyZS1lY2guY29tAAA=")
ECH_LIST = base64.b64decode(ECH_B64)
print("ECHConfigList decoded:", len(ECH_LIST), "bytes; hex head:", ECH_LIST[:24].hex())


def ext(eid: int, payload: bytes) -> bytes:
    return struct.pack(">HH", eid, len(payload)) + payload


def build_client_hello(sni: str, ech: bytes | None) -> bytes:
    # x25519 key share
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    priv = X25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()  # type: ignore[attr-defined]

    random_bytes = bytes(range(32))
    cipher_suites = struct.pack(">H", 6) + struct.pack(">HHHH", 0x1301, 0x1302, 0x1303, 0xC02F)
    # NOTE: count must match; use 4 suites -> count 4
    cipher_suites = struct.pack(">H", 4) + struct.pack(">HHHH", 0x1301, 0x1302, 0x1303, 0xC02F)

    sig_algs = struct.pack(">H", 16) + struct.pack(">HHHHHHHH",
        0x0403, 0x0503, 0x0603, 0x0804, 0x0805, 0x0806, 0x0401, 0x0501)
    groups = struct.pack(">H", 4) + struct.pack(">HH", 0x001D, 0x0017)  # x25519, secp256r1
    alpn = struct.pack(">H", 14) + b"\x00\x02h2\x00\x08http/1.1"  # list len = 4 + 10
    sup_versions = b"\x02\x03\x04\x03\x03"  # count=2, TLS1.3, TLS1.2
    # ClientKeyShare ext payload = uint16 list-len + entries(group2+len2+key)
    key_share = struct.pack(">H", 4 + len(pub)) + struct.pack(">HH", 0x001D, len(pub)) + pub

    sni_ext = ext(0, struct.pack(">H", len(sni) + 4) + b"\x00\x00" + struct.pack(">H", len(sni)) + sni.encode())
    exts = b""
    exts += sni_ext
    exts += ext(10, groups)
    exts += ext(13, sig_algs)
    exts += ext(16, alpn)
    exts += ext(43, sup_versions)
    exts += ext(51, key_share)
    if ech is not None:
        exts += ext(65037, ech)

    body = (b"\x03\x03" + random_bytes + b"\x00"  # version, random, empty session id
            + cipher_suites + b"\x01\x00"          # compression: null
            + struct.pack(">H", len(exts)) + exts)
    handshake = b"\x01" + struct.pack(">I", len(body))[1:] + body
    record = b"\x16\x03\x01" + struct.pack(">H", len(handshake)) + handshake
    return record


def probe(label: str, sni: str, ech: bytes | None) -> None:
    print(f"\n=== {label}: SNI={sni!r} ECH={'yes' if ech else 'no'} ===")
    ch = build_client_hello(sni, ech)
    print(f"  ClientHello {len(ch)} bytes")
    try:
        s = socket.create_connection((CF_IP, 443), timeout=TIMEOUT)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}")
        return
    try:
        s.sendall(ch)
        s.settimeout(TIMEOUT)
        try:
            data = s.recv(65536)
        except ConnectionResetError:
            print("  RESULT: RST (connection reset by peer)")
            return
        except socket.timeout:
            print("  RESULT: timeout (no response)")
            return
        if not data:
            print("  RESULT: EOF (peer closed)")
            return
        rtype = data[0]
        print(f"  RESULT: got {len(data)} bytes, first record type={rtype} "
              f"({'handshake' if rtype == 22 else 'alert?' if rtype == 21 else '?'})")
        if rtype == 22 and len(data) > 5:
            print(f"  handshake msg type={data[5]} (2=ServerHello, 11=Cert, ...)")
        print(f"  head: {data[:48]!r}")
    finally:
        try:
            s.close()
        except OSError:
            pass


probe("1 baseline blocked SNI", "mm.1xbet.com", None)
probe("2 baseline good SNI", "gamscdn.com", None)
probe("3 cover name only", "cloudflare-ech.com", None)
probe("4 ECH bypass hypothesis", "cloudflare-ech.com", ECH_LIST)
probe("5 real SNI + ECH ext", "mm.1xbet.com", ECH_LIST)