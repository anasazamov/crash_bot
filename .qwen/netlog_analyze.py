"""Extract context around ECH tokens in the captured net-log."""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
text = (HERE / "netlog_ech.json").read_text(encoding="utf-8", errors="replace")

print("=== context around 'encrypted_client_hello' ===")
for m in re.finditer("encrypted_client_hello", text):
    s = max(0, m.start() - 120)
    e = min(len(text), m.end() + 160)
    print(repr(text[s:e]))
    print("-" * 60)

print("\n=== context around 'ECH' (word-ish) ===")
for m in re.finditer(r"ECH", text):
    s = max(0, m.start() - 80)
    e = min(len(text), m.end() + 120)
    print(repr(text[s:e]))
    print("-" * 60)