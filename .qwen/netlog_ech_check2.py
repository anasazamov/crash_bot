"""Deeper netlog check: handshake messages + ECH status for 1xbet hosts."""
import json

d = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\netlog_ech.json"))
ev = d["events"]
const = d["constants"]
let = const.get("logEventTypes") or {}
id2name = {int(v): k for k, v in let.items()}

# 1) Any event mentioning 'ech' key or ECH-ish fields.
ech_events = []
for e in ev:
    s = json.dumps(e)
    if '"ech' in s.lower() or "encrypted_client" in s.lower():
        ech_events.append(e)
print("events mentioning ech/encrypted_client:", len(ech_events))
for e in ech_events[:4]:
    tname = id2name.get(e.get("type"), str(e.get("type")))
    print("\n===", tname, "===")
    print(json.dumps(e)[:1200])

# 2) SSL_HANDSHAKE_MESSAGE_SENT / RECEIVED events: show params keys and any with 1xbet.
hs = [e for e in ev if id2name.get(e.get("type"), "") in
      ("SSL_HANDSHAKE_MESSAGE_SENT", "SSL_HANDSHAKE_MESSAGE_RECEIVED")]
print("\nhandshake message events:", len(hs))
if hs:
    print("sample keys:", json.dumps(hs[0])[:800])
for e in hs:
    s = json.dumps(e)
    if "1xbet" in s or "cloudflare-ech" in s:
        print("\n--- 1xbet/ech handshake event ---")
        print(s[:1500])

# 3) SSL_CONNECT events with host names.
sc = [e for e in ev if id2name.get(e.get("type"), "") == "SSL_CONNECT"]
print("\nSSL_CONNECT events:", len(sc))
for e in sc[:10]:
    print(json.dumps(e)[:600])