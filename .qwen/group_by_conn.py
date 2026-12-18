"""Group netlog events by connection_id; report per-QUIC-session host + outcome."""
import json
from collections import defaultdict

PATH = r"D:\Crash Bot\crash_bot\.qwen\netlog_now.json"
doc = json.load(open(PATH, encoding="utf-8", errors="replace"))
consts = doc.get("constants", {})
events = doc.get("events", [])
id2name = {v: k for k, v in consts.get("logEventTypes", {}).items()}
err2name = {v: k for k, v in consts.get("netError", {}).items()}
quicerr = {v: k for k, v in consts.get("quicError", {}).items()}


def ename(t):
    return id2name.get(t, f"?{t}")


# connection_id -> aggregated info
info = defaultdict(lambda: {"host": None, "handshake_complete": False,
                            "crypto_recv": 0, "packets": 0, "errors": [],
                            "cert": None, "alpn": None, "first_ts": None,
                            "last_ts": None, "events": []})

for ev in events:
    name = ename(ev.get("type"))
    params = ev.get("params", {})
    if not isinstance(params, dict):
        continue
    cid = params.get("connection_id")
    ts = ev.get("time")
    if not cid:
        continue
    rec = info[cid]
    if rec["first_ts"] is None:
        rec["first_ts"] = ts
    rec["last_ts"] = ts
    if params.get("host"):
        rec["host"] = params["host"]
    if name == "QUIC_SESSION_CRYPTO_HANDSHAKE_COMPLETE":
        rec["handshake_complete"] = True
    if name == "QUIC_SESSION_CRYPTO_FRAME_RECEIVED":
        rec["crypto_recv"] += 1
    if "PACKET" in name or name == "QUIC_SESSION_PACKET_SENT" or "PACKET_RECEIVED" in name:
        rec["packets"] += 1
    if name == "QUIC_SESSION_CERTIFICATE_VERIFIED":
        rec["cert"] = params.get("subjects")
    if name == "QUIC_SESSION_ALPN_NEGOTIATED" or "alpn" in str(params).lower():
        if params.get("next_proto") or params.get("alpn"):
            rec["alpn"] = params
    # errors
    for k, v in params.items():
        if isinstance(v, int) and v < 0 and v in err2name:
            rec["errors"].append(err2name[v])
        if isinstance(v, int) and v in quicerr and "QUIC" in name:
            rec["errors"].append("quic:" + quicerr[v])

print("connection_id summaries (only those with a host or handshake):")
for cid, rec in info.items():
    if rec["host"] or rec["handshake_complete"] or rec["crypto_recv"]:
        errs = sorted(set(rec["errors"]))
        print(f"  cid={cid} host={rec['host']} hs_complete={rec['handshake_complete']} "
              f"crypto_recv={rec['crypto_recv']} packets={rec['packets']} "
              f"cert={rec['cert']} errors={errs[:6]}")