"""Find handshake events containing 'cloudflare-ech.com' and identify their source/role."""
import base64
import json
import struct

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

for e in ev:
    tname = id2name.get(e.get("type"), "")
    if tname not in ("SSL_HANDSHAKE_MESSAGE_SENT", "SSL_HANDSHAKE_MESSAGE_RECEIVED"):
        continue
    b64 = e.get("params", {}).get("bytes")
    if not b64:
        continue
    raw = base64.b64decode(b64)
    if b"cloudflare-ech.com" not in raw:
        continue
    src = e.get("source", {}).get("id")
    # Identify record type: first byte 22 = handshake; check msg type at +5.
    htype = raw[5] if len(raw) > 5 else -1
    print(f"\n=== {tname} src={src} handshake_msg_type={htype} (1=CH,2=SH) len={len(raw)} ===")
    # Parse extension list if ClientHello.
    if htype == 1:
        i = 5
        rlen = struct.unpack(">H", raw[3:5])[0]
        body = raw[i + 4:i + 4 + rlen]
        j = 1 + 32 + 1 + body[33]
        cs_len = struct.unpack(">H", body[j:j + 2])[0]
        j += 2 + cs_len
        j += 1 + body[j]
        ext_len = struct.unpack(">H", body[j:j + 2])[0]
        k = j + 2
        end = k + ext_len
        while k + 4 <= end:
            eid, elen = struct.unpack(">HH", body[k:k + 4])
            print(f"  ext {hex(eid)} len={elen}")
            if eid == 0:  # SNI
                seg = body[k + 4:k + 4 + elen]
                print("   SNI ext bytes:", seg[:60])
            if eid == 65037 or (0xFDE0 <= eid <= 0xFE0F):  # ECH or GREASE-ECH
                seg = body[k + 4:k + 4 + elen]
                print("   ECH ext bytes:", seg[:120])
            k += 4 + elen
    else:
        print("  raw head:", raw[:80])