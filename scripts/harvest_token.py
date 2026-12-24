"""Harvest the current 1xbet refresh token from the connected Android phone.

Method (productized from .qwen/disk_test.py research):
  1. adb (rooted phone) grep -r for JWT-shaped strings under
     /data/data/org.xbet.client1/ (app data: shared_prefs, cache, files).
  2. Decode each JWT payload; long-lived refresh tokens have exp far in the
     future (> now + 1 day; observed exp ~2038). Access tokens expire in ~20 min.
  3. POST candidates (newest exp first) to /UserAuth/RefreshToken; the first
     Success response yields a fresh access token AND a rotated refresh token.
  4. Write:
       .qwen/refresh_token.txt   - bare refresh token (direct_client seed file)
       .qwen/direct_session.json - {"access_token", "refresh_token", "obtained_at"}
     direct_client.load_tokens() prefers the session file, so BOTH are written.

Usage:  python scripts/harvest_token.py
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PKG = "org.xbet.client1"
APP_DATA = f"/data/data/{PKG}"
REFRESH_URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
JWT_RE = re.compile(rb"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SEED_FILE = PROJECT_ROOT / ".qwen" / "refresh_token.txt"
SESSION_FILE = PROJECT_ROOT / ".qwen" / "direct_session.json"


def jwt_exp(token: str) -> float | None:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return float(json.loads(base64.urlsafe_b64decode(payload)).get("exp"))
    except (IndexError, ValueError, json.JSONDecodeError):
        return None


def grep_phone_jwts() -> list[str]:
    """Rooted grep over the app's data dir; returns raw JWT strings.

    Scans the small, JWT-bearing dirs individually (a recursive grep over
    all of /data/data/<pkg>/ hangs on huge cache blobs)."""
    found: list[str] = []
    for sub in ("shared_prefs", "files", "cache", "databases", "app_webview"):
        cmd = [
            "adb", "shell",
            f"su -c \"grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' "
            f"{APP_DATA}/{sub}/ 2>/dev/null | head -c 20000000\"",
        ]
        try:
            out = subprocess.run(cmd, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            print(f"      (timeout scanning {sub}, skipping)")
            continue
        if out.returncode != 0 and not out.stdout:
            print(f"      (grep {sub} rc={out.returncode}: "
                  f"{out.stderr.decode(errors='replace')[:120].strip()})")
            continue
        hits = [m.group().decode() for m in JWT_RE.finditer(out.stdout)]
        print(f"      {sub}: {len(hits)} JWT occurrences")
        found.extend(hits)
    if not found:
        raise RuntimeError("adb grep found no JWTs in any app-data subdir")
    return found


def refresh_call(token: str) -> dict | None:
    body = json.dumps({"RefreshToken": token, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(REFRESH_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as exc:  # noqa: BLE001
        print(f"  refresh error: {exc}")
        return None
    if not data.get("Success"):
        return None
    return data.get("Value") or {}


def main() -> int:
    print(f"[1/4] grepping JWTs from {APP_DATA} on phone ...")
    tokens = grep_phone_jwts()
    print(f"      found {len(tokens)} JWT occurrences")
    if not tokens:
        print("ERROR: no JWTs found on device (is the app logged in?)", file=sys.stderr)
        return 1

    now = time.time()
    seen: dict[str, float | None] = {}
    for tok in tokens:
        exp = jwt_exp(tok)
        if tok not in seen or (exp or 0) > (seen[tok] or 0):
            seen[tok] = exp

    candidates = sorted(
        ((exp, tok) for tok, exp in seen.items() if exp and exp > now + 86400),
        key=lambda x: -x[0],
    )
    print(f"[2/4] {len(seen)} unique JWTs, {len(candidates)} long-lived RT candidates")
    if not candidates:
        print("ERROR: no long-lived refresh-token candidate on device", file=sys.stderr)
        return 1

    print("[3/4] validating candidates against /UserAuth/RefreshToken ...")
    for exp, tok in candidates:
        value = refresh_call(tok)
        if not value or not value.get("Token") or not value.get("RefreshToken"):
            continue
        new_rt = value["RefreshToken"]
        new_exp = jwt_exp(new_rt)
        SEED_FILE.parent.mkdir(parents=True, exist_ok=True)
        SEED_FILE.write_text(new_rt, encoding="utf-8")
        SESSION_FILE.write_text(
            json.dumps(
                {
                    "access_token": value["Token"],
                    "refresh_token": new_rt,
                    "obtained_at": time.time(),
                }
            ),
            encoding="utf-8",
        )
        print(f"[4/4] OK: rotated RT exp={new_exp} ({time.strftime('%Y-%m-%d', time.gmtime(new_exp)) if new_exp else '?'})")
        print(f"      wrote {SEED_FILE}")
        print(f"      wrote {SESSION_FILE}")
        return 0

    print("ERROR: no disk RT candidate worked", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())