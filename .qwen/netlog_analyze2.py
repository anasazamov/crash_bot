"""Search net-log for DoH activity, mm.1xbet.com resolution, and the ECH config."""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
text = (HERE / "netlog_ech.json").read_text(encoding="utf-8", errors="replace")

# base64 fragment of "cloudflare-ech.com" as it would appear inside an ech= config
CF_ECH_B64 = "Y2xvdWRmbGFyZS1lY2guY29t"

for label, pat in [
    ("DoH endpoint 'dns-query'", "dns-query"),
    ("DoH host 'cloudflare-dns'", "cloudflare-dns"),
    ("ECH cover b64 'cloudflare-ech.com'", CF_ECH_B64),
    ("literal 'cloudflare-ech.com'", "cloudflare-ech.com"),
    ("HTTPS/SVCB type=65", '"type":65'),
    ("host_resolver HTTPS", "HTTPS"),
]:
    print(f"{label}: {text.count(pat)} occurrences")

print("\n=== contexts for 'mm.1xbet.com' (first 12) ===")
n = 0
for m in re.finditer(re.escape("mm.1xbet.com"), text):
    s = max(0, m.start() - 90)
    e = min(len(text), m.end() + 90)
    print(repr(text[s:e]))
    print("-" * 50)
    n += 1
    if n >= 12:
        break