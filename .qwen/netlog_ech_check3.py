"""Decode netlog TLS handshake bytes; check 1xbet ClientHellos for ECH ext (65037/GREASE)."""
import base64
import json
import struct

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}


def parse_extensions(blob):
    """blob = ClientHello body after random (caller slices). Returns list of ext ids."""
    ids = []
    i = 0
    n = len(blob)
    while i + 4 <= n:
        eid, elen = struct.unpack(">HH", blob[i:i + 4])
        ids.append((eid, elen))
        i += 4 + elen
    return ids


def find_client_hellos(raw):
    """Yield (sni_bytes, ext_ids) for each ClientHello record in raw bytes."""
    out = []
    i = 0
    while i + 5 <= len(raw):
        ctype = raw[i]
        if ctype != 22:  # handshake
            break
        rlen = struct.unpack(">H", raw[i + 3:i + 5])[0]
        body = raw[i + 5:i + 5 + rlen]
        if body and body[0] == 1:  # ClientHello
            # skip version(1)+random(32)+sid_len(1)
            j = 1 + 32 + 1 + body[33]
            # cipher suites
            cs_len = struct.unpack(">H", body[j:j + 2])[0]
            j += 2 + cs_len
            # compression
            comp_len = body[j]
            j += 1 + comp_len
            # extensions length
            if j + 2 <= len(body):
                ext_len = struct.unpack(">H", body[j:j + 2])[0]
                exts = parse_extensions(body[j + 2:j + 2 + ext_len])
                sni = b""
                for eid, elen in exts:
                    if eid == 0:
                        # server_name ext: locate inside
                        pass
                # find SNI raw
                k = body.find(b"\x00\x00", j)
                out.append((body, exts))
                i += 5 + rlen
                continue
        i += 5 + rlen if rlen else 1
    return out


hs = [e for e in ev if id2name.get(e.get("type"), "") in
      ("SSL_HANDSHAKE_MESSAGE_SENT", "SSL_HANDSHAKE_MESSAGE_RECEIVED")]
print("handshake events:", len(hs))

for e in hs:
    b64 = e.get("params", {}).get("bytes")
    if not b64:
        continue
    try:
        raw = base64.b64decode(b64)
    except Exception:
        continue
    if b"1xbet" not in raw:
        continue
    tname = id2name.get(e.get("type"))
    src = e.get("source", {}).get("id")
    print(f"\n=== {tname} src={src} len={len(raw)} ===")
    # extract SNI
    idx = raw.find(b"1xbet")
    print("SNI ctx:", raw[max(0, idx - 30):idx + 30])
    # parse client hello extensions if this is a CH
    for body, exts in find_client_hellos(raw):
        ids = [eid for eid, _ in exts]
        has_ech = any(eid == 65037 or (0xA0A0 <= eid <= 0xFFFF and eid % 31 == 0 and eid != 0xFDEB) for eid in ids)
        print("ext ids:", [hex(x) for x in ids])
        print("has ECH-ish ext:", has_ech, "| 65037 present:", 65037 in ids)