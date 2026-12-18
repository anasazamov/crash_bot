"""Hexdump + strict parse of the FIXED hand-built ClientHello, and test it
against a known-good Cloudflare IP (cloudflare-dns.com) to isolate whether
decode_error is a CH-encoding bug or target-specific."""
import socket
import struct

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey


def ext(eid: int, payload: bytes) -> bytes:
    return struct.pack(">HH", eid, len(payload)) + payload


def build_client_hello(sni: str, ech: bytes | None = None) -> bytes:
    priv = X25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    random_bytes = bytes(range(32))
    # cipher_suites length field is in BYTES: 4 suites * 2 = 8
    cipher_suites = struct.pack(">H", 8) + struct.pack(">HHHH", 0x1301, 0x1302, 0x1303, 0xC02F)
    sig_algs = struct.pack(">H", 16) + struct.pack(">HHHHHHHH",
        0x0403, 0x0503, 0x0603, 0x0804, 0x0805, 0x0806, 0x0401, 0x0501)
    groups = struct.pack(">H", 4) + struct.pack(">HH", 0x001D, 0x0017)
    alpn = struct.pack(">H", 14) + b"\x00\x02h2\x00\x08http/1.1"
    sup_versions = b"\x02\x03\x04\x03\x03"
    key_share = struct.pack(">H", 4 + len(pub)) + struct.pack(">HH", 0x001D, len(pub)) + pub
    sni_ext = ext(0, struct.pack(">H", len(sni) + 4) + b"\x00\x00" + struct.pack(">H", len(sni)) + sni.encode())
    exts = sni_ext + ext(10, groups) + ext(13, sig_algs) + ext(16, alpn) + ext(43, sup_versions) + ext(51, key_share)
    if ech is not None:
        exts += ext(65037, ech)
    body = (b"\x03\x03" + random_bytes + b"\x00" + cipher_suites + b"\x01\x00"
            + struct.pack(">H", len(exts)) + exts)
    handshake = b"\x01" + struct.pack(">I", len(body))[1:] + body
    return b"\x16\x03\x01" + struct.pack(">H", len(handshake)) + handshake


def strict_parse(ch: bytes) -> None:
    assert ch[0] == 0x16, "not a handshake record"
    rlen = struct.unpack(">H", ch[3:5])[0]
    print(f"record len={rlen} actual={len(ch)-5} {'OK' if rlen==len(ch)-5 else 'MISMATCH'}")
    hs = ch[5:5+rlen]
    assert hs[0] == 1, "not ClientHello"
    hlen = int.from_bytes(hs[1:4], "big")
    print(f"handshake len={hlen} actual={len(hs)-4} {'OK' if hlen==len(hs)-4 else 'MISMATCH'}")
    body = hs[4:]
    print(f"legacy_version={body[0:2].hex()} random={body[2:34].hex()[:12]}...")
    sid_len = body[34]
    print(f"sid_len={sid_len}")
    j = 35 + sid_len
    cs_len = struct.unpack(">H", body[j:j+2])[0]
    print(f"cs_len={cs_len} suites={[hex(x) for x in struct.unpack(f'>{cs_len//2}H', body[j+2:j+2+cs_len])]}")
    j += 2 + cs_len
    comp_len = body[j]
    print(f"comp_len={comp_len} methods={body[j+1:j+1+comp_len].hex()}")
    j += 1 + comp_len
    ext_total = struct.unpack(">H", body[j:j+2])[0]
    print(f"ext_total={ext_total} remaining={len(body)-j-2} {'OK' if ext_total==len(body)-j-2 else 'MISMATCH'}")
    k = j + 2
    end = k + ext_total
    names = {0:"server_name",10:"supported_groups",13:"sig_algs",16:"alpn",43:"supported_versions",51:"key_share",65037:"ECH"}
    while k + 4 <= end:
        eid, elen = struct.unpack(">HH", body[k:k+4])
        payload = body[k+4:k+4+elen]
        print(f"  ext {names.get(eid,hex(eid))} (id={eid}) len={elen} payload={payload.hex()[:70]}")
        # per-extension sanity
        if eid == 0:  # server_name
            ll = struct.unpack(">H", payload[0:2])[0]
            print(f"     server_name list_len={ll} expected={len(payload)-2} {'OK' if ll==len(payload)-2 else 'MISMATCH'}")
        if eid == 16:  # alpn
            ll = struct.unpack(">H", payload[0:2])[0]
            print(f"     alpn list_len={ll} expected={len(payload)-2} {'OK' if ll==len(payload)-2 else 'MISMATCH'}")
        if eid == 51:  # key_share
            ll = struct.unpack(">H", payload[0:2])[0]
            print(f"     key_share list_len={ll} expected={len(payload)-2} {'OK' if ll==len(payload)-2 else 'MISMATCH'}")
        if eid == 10:  # supported_groups
            ll = struct.unpack(">H", payload[0:2])[0]
            print(f"     groups list_len={ll} expected={len(payload)-2} {'OK' if ll==len(payload)-2 else 'MISMATCH'}")
        if eid == 13:  # sig_algs
            ll = struct.unpack(">H", payload[0:2])[0]
            print(f"     sig_algs list_len={ll} expected={len(payload)-2} {'OK' if ll==len(payload)-2 else 'MISMATCH'}")
        k += 4 + elen
    print(f"parsed exts end={k} expected={end} {'OK' if k==end else 'MISMATCH'}")


def probe(ip: str, sni: str, label: str) -> None:
    print(f"\n=== {label}: {ip} SNI={sni!r} ===")
    ch = build_client_hello(sni)
    strict_parse(ch)
    try:
        s = socket.create_connection((ip, 443), timeout=10)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}")
        return
    try:
        s.sendall(ch)
        s.settimeout(10)
        try:
            data = s.recv(65536)
        except ConnectionResetError:
            print("  RESULT: RST")
            return
        except socket.timeout:
            print("  RESULT: timeout")
            return
        if not data:
            print("  RESULT: EOF")
            return
        rtype = data[0]
        print(f"  RESULT: {len(data)}b type={rtype} ({'handshake' if rtype==22 else 'alert' if rtype==21 else '?'})")
        if rtype == 21 and len(data) >= 7:
            print(f"  ALERT level={data[5]} desc={data[6]} ({'decode_error' if data[6]==0x32 else data[6]})")
        if rtype == 22 and len(data) > 5:
            print(f"  handshake msg type={data[5]} (2=ServerHello)")
    finally:
        try: s.close()
        except OSError: pass


# Test against known-good Cloudflare IP with a definitely-valid SNI.
probe("104.16.248.249", "cloudflare-dns.com", "known-good CF IP + valid SNI")
# Test against the 1xbet CF IP with gamscdn SNI (worked via Python ssl earlier).
probe("104.18.41.64", "gamscdn.com", "1xbet CF IP + gamscdn SNI")