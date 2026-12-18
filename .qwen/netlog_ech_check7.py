"""Parse src-146 (mm.1xbet.com) ClientHello extensions; check for its ServerHello."""
import base64
import json
import struct

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

# 1) Parse every SSL_HANDSHAKE_MESSAGE_SENT as raw handshake msg (type at [0], len [1:4]).
for e in ev:
    tname = id2name.get(e.get("type"), "")
    if tname != "SSL_HANDSHAKE_MESSAGE_SENT":
        continue
    raw = base64.b64decode(e["params"]["bytes"])
    if not raw or raw[0] != 1:
        continue
    mlen = struct.unpack(">I", b"\x00" + raw[1:4])[0]
    if mlen + 4 != len(raw):
        print(f"src={e['source']['id']}: length mismatch {mlen+4} vs {len(raw)}")
        continue
    body = raw[4:]
    src = e["source"]["id"]
    if len(body) < 38:
        print(f"src={src}: too short ({len(body)})")
        continue
    sid_len = body[33]
    j = 1 + 32 + 1 + sid_len
    if j + 2 > len(body):
        print(f"src={src}: truncated at cipher lists")
        continue
    cs_len = struct.unpack(">H", body[j:j + 2])[0]
    j += 2 + cs_len
    if j >= len(body):
        print(f"src={src}: truncated at compression")
        continue
    j += 1 + body[j]
    if j + 2 > len(body):
        print(f"src={src}: truncated at ext len")
        continue
    ext_len = struct.unpack(">H", body[j:j + 2])[0]
    k = j + 2
    end = min(k + ext_len, len(body))
    exts = []
    sni = b""
    ech_seg = b""
    while k + 4 <= end:
        eid, elen = struct.unpack(">HH", body[k:k + 4])
        seg = body[k + 4:k + 4 + elen]
        exts.append(eid)
        if eid == 0:
            sni = seg
        if eid in (65037, 0xFE0B):  # ECH or GREASE variant
            ech_seg = seg
        k += 4 + elen
    print(f"\nsrc={src} ClientHello: {len(exts)} exts")
    print("  ext ids:", [hex(x) for x in exts])
    print("  SNI ext:", sni[:50])
    print("  ECH ext:", ech_seg[:100] if ech_seg else "NONE")
    if b"cloudflare-ech" in sni or ech_seg:
        print("  >>> ECH ClientHello detected")

# 2) Which sources got a ServerHello (type 2) received?
print("\n--- received handshake msg types by src ---")
for e in ev:
    tname = id2name.get(e.get("type"), "")
    if tname != "SSL_HANDSHAKE_MESSAGE_RECEIVED":
        continue
    raw = base64.b64decode(e["params"]["bytes"])
    src = e["source"]["id"]
    head = raw[:6]
    print(f"src={src} len={len(raw)} head={head!r}")