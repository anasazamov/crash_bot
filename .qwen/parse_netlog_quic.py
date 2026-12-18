"""Parse a Chrome netlog JSON and report QUIC / SSL / socket / DNS events for 1xbet.

Goal: determine whether QUIC (with ECH) was attempted and whether it succeeded or
failed, in the run that did NOT pass --disable-quic.
"""
import json
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else r"D:\Crash Bot\crash_bot\.qwen\netlog_now.json"

raw = open(PATH, encoding="utf-8", errors="replace").read()
print("file_len", len(raw))

doc = json.loads(raw)
print("top_level_keys", sorted(doc.keys()) if isinstance(doc, dict) else type(doc))

events = []
if isinstance(doc, dict):
    for key in ("events", "log", "traceEvents"):
        if key in doc and isinstance(doc[key], list):
            events = doc[key]
            print("events_key", key)
            break

print("event_count", len(events))
if events:
    print("sample_keys", sorted(events[0].keys())[:20])

# Collect interesting events.
NAME_KEYS = ("type", "name", "event", "module", "source_event", "constant")


def get_name(ev):
    for k in NAME_KEYS:
        if k in ev and isinstance(ev[k], str):
            return ev[k]
    return ""


def get_args(ev):
    for k in ("args", "params", "data"):
        if k in ev:
            return ev[k]
    return {}


WANT_NAME = ("QUIC", "SSL", "SOCKET", "TCP", "DNS", "HTTP_STREAM", "URL_REQUEST",
             "ECH", "TRANSPORT", "HSTS", "ALPN", "CERT")
hits = []
for ev in events:
    name = get_name(ev)
    args = get_args(ev)
    blob = json.dumps(args) if isinstance(args, (dict, list)) else str(args)
    interesting = any(w in name.upper() for w in WANT_NAME)
    has_1xbet = "1xbet" in blob or "1xbet" in name
    if interesting or has_1xbet:
        hits.append((name, blob[:300]))

print("hits", len(hits))
for name, blob in hits[:120]:
    print(f"  {name}: {blob}")

print("\n===== FULL DUMP: QUIC / connection-outcome / ECH events =====")
KEYWORDS = ("using_quic", "connection_id", "next_proto", "ech_config", "quic",
            "alpn", "ssl_connect", "handshake", "ERR_", "error", "reset")
for ev in events:
    params = get_args(ev)
    blob = json.dumps(params) if isinstance(params, (dict, list)) else str(params)
    low = blob.lower()
    t = ev.get("type")
    if any(k in low for k in KEYWORDS) and ("1xbet" in blob or "quic" in low
                                            or "next_proto" in low or "connection_id" in low):
        print(f"TYPE={t!r} PHASE={ev.get('phase')} SOURCE={ev.get('source')}")
        print(f"   {blob[:500]}")