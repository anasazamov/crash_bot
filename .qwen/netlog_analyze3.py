"""Where does the ECH b64 live, and was an ECH ClientHello event emitted?"""
from __future__ import annotations

import re
from pathlib import Path

text = (Path(__file__).resolve().parent / "netlog_ech.json").read_text(
    encoding="utf-8", errors="replace"
)
CF_ECH_B64 = "Y2xvdWRmbGFyZS1lY2guY29t"

print(f"event type 83 (SSL_ENCRYPTED_CLIENT_HELLO) '\"type\":83': {text.count(chr(34)+'type'+chr(34)+':83')}")
print(f"event type 67 (SSL_ECH_CONFIG_LIST) '\"type\":67': {text.count(chr(34)+'type'+chr(34)+':67')}")
print(f"event type 111 (RESTART_WITH_ECH_CONFIG_LIST): {text.count(chr(34)+'type'+chr(34)+':111')}")

print("\n=== contexts around ECH cover b64 (first 6) ===")
n = 0
for m in re.finditer(re.escape(CF_ECH_B64), text):
    s = max(0, m.start() - 200)
    e = min(len(text), m.end() + 120)
    print(repr(text[s:e]))
    print("-" * 60)
    n += 1
    if n >= 6:
        break