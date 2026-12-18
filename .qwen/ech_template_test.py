"""Use Python's known-good ClientHello as a TEMPLATE. Re-encode it with a
different SNI and/or an appended ECH extension, then raw-send to test the ECH
bypass hypothesis cleanly (no more minimal-CH decode_error confound)."""
import socket
import ssl
import struct
import base64

IP = "104.18.41.64"
TIMEOUT = 10

ECH_B64 = ("AEX+DQBBnQAgACAZ30vGA+B5e8wTHIUuTRXNletlUWb4TnfQE96lKHccfAAEAAEAAQASY2xvdWRmbGFyZS1lY2guY29tAAA=")
ECH_LIST = base64.b64decode(ECH_B64)


def capture_python_ch(base_sni: str) -> bytes:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_alpn_protocols(["h2", "http/1.1"])
    bio_in = ssl.MemoryBIO()
    bio_out = ssl.MemoryBIO()
    sslobj = ctx.wrap_bio(bio_in, bio_out, server_hostname=base_sni)
    try:
        sslobj.do_handshake()
    except ssl.SSLWantReadError:
        pass
    except ssl.SSLError:
        pass
    return bio_out.read()


def parse_ch(blob: bytes):
    """Return (fixed_prefix, ext_list) where ext_list is [(id, payload)]."""
    # blob = record(s). First handshake record should be ClientHello.
    assert blob[0] == 22, "not handshake record"
    rlen = struct.unpack(">H", blob[3:5])[0]
    hs = blob[5:5 + rlen]
    assert hs[0] == 1, "not ClientHello"
    hlen = int.from_bytes(hs[1:4], "big")
    body = hs[4:4 + hlen]
    # legacy_version(2) random(32)
    j = 2 + 32
    sid_len = body[j]
    j += 1 + sid_len
    cs_len = struct.unpack(">H", body[j:j + 2])[0]
    j += 2 + cs_len
    comp_len = body[j]
    j += 1 + comp_len
    ext_total = struct.unpack(">H", body[j:j + 2])[0]
    j += 2
    pre_exts_len = j  # snapshot: body up to & incl ext_total field (BEFORE exts)
    end = j + ext_total
    exts = []
    while j + 4 <= end:
        eid, elen = struct.unpack(">HH", body[j:j + 4])
        exts.append((eid, body[j + 4:j + 4 + elen]))
        j += 4 + elen
    rec_hdr = blob[:5]
    hs_hdr = hs[:4]
    body_pre_exts = body[:pre_exts_len]
    return rec_hdr, hs_hdr, body_pre_exts, exts


def rebuild(rec_hdr: bytes, hs_hdr: bytes, body_pre_exts: bytes, exts: list) -> bytes:
    ext_blob = b"".join(struct.pack(">HH", eid, len(pl)) + pl for eid, pl in exts)
    body = body_pre_exts[:-2] + struct.pack(">H", len(ext_blob)) + ext_blob
    hs = hs_hdr[:1] + struct.pack(">I", len(body))[1:] + body
    return rec_hdr[:3] + struct.pack(">H", len(hs)) + hs


def set_sni(exts: list, sni: str) -> list:
    name = sni.encode()
    sni_payload = struct.pack(">H", len(name) + 4) + b"\x00\x00" + struct.pack(">H", len(name)) + name
    out = []
    replaced = False
    for eid, pl in exts:
        if eid == 0 and not replaced:
            out.append((0, sni_payload))
            replaced = True
        else:
            out.append((eid, pl))
    if not replaced:
        out.insert(0, (0, sni_payload))
    return out


def add_ech(exts: list) -> list:
    return [e for e in exts if e[0] != 65037] + [(65037, ECH_LIST)]


def remove_ech(exts: list) -> list:
    return [e for e in exts if e[0] != 65037]


def probe(label: str, template: bytes, sni: str, ech: bool) -> None:
    rec_hdr, hs_hdr, body_pre, exts = parse_ch(template)
    exts = set_sni(exts, sni)
    exts = add_ech(exts) if ech else remove_ech(exts)
    ch = rebuild(rec_hdr, hs_hdr, body_pre, exts)
    print(f"\n=== {label}: SNI={sni!r} ECH={'yes' if ech else 'no'} ({len(ch)}b) ===")
    try:
        s = socket.create_connection((IP, 443), timeout=TIMEOUT)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}")
        return
    try:
        s.sendall(ch)
        s.settimeout(TIMEOUT)
        try:
            data = s.recv(65536)
        except ConnectionResetError:
            print("  RESULT: RST (ISP reset)")
            return
        except socket.timeout:
            print("  RESULT: timeout")
            return
        if not data:
            print("  RESULT: EOF")
            return
        rtype = data[0]
        if rtype == 21 and len(data) >= 7:
            print(f"  RESULT: ALERT level={data[5]} desc={data[6]}")
        elif rtype == 22 and len(data) > 5:
            print(f"  RESULT: ServerHello (type={data[5]}) -> TLS OK")
        else:
            print(f"  RESULT: {len(data)}b type={rtype}")
    finally:
        try: s.close()
        except OSError: pass


# Capture template with a definitely-good SNI.
template = capture_python_ch("gamscdn.com")
print(f"template captured: {len(template)} bytes")

# Self-check: re-encode template with its own SNI, no ECH -> must be byte-identical.
_rh, _hh, _bp, _ex = parse_ch(template)
# Dump parse internals to find the off-by-one.
import struct as _st
_hs = template[5:5 + _st.unpack(">H", template[3:5])[0]]
_body = _hs[4:]
_j = 2 + 32
_sid_len = _body[_j]
_j += 1 + _sid_len
_cs_len = _st.unpack(">H", _body[_j:_j+2])[0]
_j += 2 + _cs_len
_comp_len = _body[_j]
_j += 1 + _comp_len
_ext_total = _st.unpack(">H", _body[_j:_j+2])[0]
print(f"  parse internals: sid_len={_sid_len} cs_len={_cs_len} comp_len={_comp_len} ext_total={_ext_total}")
print(f"  ext block starts at body offset {_j+2}; body len={len(_body)}; ext data spans {len(_body)-(_j+2)} bytes")
_ext_sum = sum(4 + len(pl) for _eid, pl in _ex)
print(f"  parsed {len(_ex)} exts; sum(4+len)={_ext_sum} (ext_total={_ext_total}) {'MATCH' if _ext_sum==_ext_total else 'MISMATCH'}")
for _eid, _pl in _ex:
    print(f"     ext id={_eid} len={len(_pl)}")
# Lossless check WITHOUT touching SNI:
_re_plain = rebuild(_rh, _hh, _bp, _ex)
print(f"rebuild(parsed exts, no set_sni): {len(_re_plain)} bytes; identical={_re_plain == template}")
# Compare SNI payloads:
_tmpl_sni = next(pl for eid, pl in _ex if eid == 0)
_new_sni_pl = next(pl for eid, pl in set_sni(_ex, "gamscdn.com") if eid == 0)
print(f"  tmpl SNI payload ({len(_tmpl_sni)}b): {_tmpl_sni.hex()}")
print(f"  new  SNI payload ({len(_new_sni_pl)}b): {_new_sni_pl.hex()}")
_re = rebuild(_rh, _hh, _bp, set_sni(_ex, "gamscdn.com"))
print(f"re-encode self-check: {len(_re)} bytes (template {len(template)})")
if _re != template:
    n = min(len(_re), len(template))
    for i in range(n):
        if _re[i] != template[i]:
            print(f"  FIRST DIFF at byte {i}: re={_re[i]:02x} tmpl={template[i]:02x}")
            print(f"    re   [{max(0,i-8)}:{i+8}] = {_re[max(0,i-8):i+8].hex()}")
            print(f"    tmpl [{max(0,i-8)}:{i+8}] = {template[max(0,i-8):i+8].hex()}")
            break
    else:
        print(f"  prefix identical; length differs: re={len(_re)} tmpl={len(template)}")
        print(f"  re tail: {_re[n-8:].hex()}")
        print(f"  tm tail: {template[n-8:].hex()}")
else:
    print("  re-encode is byte-identical to template (lossless)")

probe("A good SNI, no ECH (control)", template, "gamscdn.com", False)
probe("B blocked SNI, no ECH", template, "mm.1xbet.com", False)
probe("C cover SNI, no ECH", template, "cloudflare-ech.com", False)
probe("D cover SNI + ECH (bypass hypothesis)", template, "cloudflare-ech.com", True)
probe("E real SNI + ECH (opportunistic)", template, "mm.1xbet.com", True)