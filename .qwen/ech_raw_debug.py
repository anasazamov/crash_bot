"""Hexdump + strict re-parse of the hand-built ClientHello."""
import struct

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey


def ext(eid: int, payload: bytes) -> bytes:
    return struct.pack(">HH", eid, len(payload)) + payload


def build_client_hello(sni: str) -> bytes:
    priv = X25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    random_bytes = bytes(range(32))
    cipher_suites = struct.pack(">H", 4) + struct.pack(">HHHH", 0x1301, 0x1302, 0x1303, 0xC02F)
    sig_algs = struct.pack(">H", 16) + struct.pack(">HHHHHHHH",
        0x0403, 0x0503, 0x0603, 0x0804, 0x0805, 0x0806, 0x0401, 0x0501)
    groups = struct.pack(">H", 4) + struct.pack(">HH", 0x001D, 0x0017)
    alpn = struct.pack(">H", 15) + b"\x00\x02h2\x00\x08http/1.1"
    sup_versions = b"\x02\x03\x04\x03\x03"
    key_share = struct.pack(">HH", 0x001D, len(pub)) + pub
    sni_ext = ext(0, struct.pack(">H", len(sni) + 4) + b"\x00\x00" + struct.pack(">H", len(sni)) + sni.encode())
    exts = sni_ext + ext(10, groups) + ext(13, sig_algs) + ext(16, alpn) + ext(43, sup_versions) + ext(51, key_share)
    body = (b"\x03\x03" + random_bytes + b"\x00" + cipher_suites + b"\x01\x00"
            + struct.pack(">H", len(exts)) + exts)
    handshake = b"\x01" + struct.pack(">I", len(body))[1:] + body
    return b"\x16\x03\x01" + struct.pack(">H", len(handshake)) + handshake


ch = build_client_hello("gamscdn.com")
print("total len:", len(ch))
print("hex:", ch.hex())

# Strict re-parse.
assert ch[0] == 0x16
rlen = struct.unpack(">H", ch[3:5])[0]
print("record len:", rlen, "actual:", len(ch) - 5)
hs = ch[5:5 + rlen]
assert hs[0] == 1
hlen = int.from_bytes(hs[1:4], "big")
print("handshake len:", hlen, "actual:", len(hs) - 4)
body = hs[4:]
print("version:", body[0:2].hex())
print("random:", body[2:34].hex()[:16], "...")
sid_len = body[34]
print("sid_len:", sid_len)
j = 35 + sid_len
cs_len = struct.unpack(">H", body[j:j + 2])[0]
print("cs_len:", cs_len, "suites:", [hex(x) for x in struct.unpack(f">{cs_len//2}H", body[j+2:j+2+cs_len])])
j += 2 + cs_len
comp_len = body[j]
print("comp methods:", comp_len, body[j+1:j+1+comp_len].hex())
j += 1 + comp_len
ext_total = struct.unpack(">H", body[j:j + 2])[0]
print("ext_total:", ext_total, "remaining:", len(body) - j - 2)
k = j + 2
end = k + ext_total
while k + 4 <= end:
    eid, elen = struct.unpack(">HH", body[k:k + 4])
    print(f"  ext {hex(eid)} len={elen} payload={body[k+4:k+4+elen].hex()[:60]}")
    k += 4 + elen
print("parsed exts end:", k, "expected:", end)