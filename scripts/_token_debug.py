"""Throwaway debug: inspect JWTs on phone vs old RT, and try RefreshToken on both."""
import base64
import json
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFRESH_URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"


def exp_iso(tok: str):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        d = json.loads(base64.urlsafe_b64decode(p))
        return d.get("exp"), time.strftime("%Y-%m-%d %H:%M", time.gmtime(d["exp"])) if d.get("exp") else "?"
    except Exception:
        return None, "?"


def sh(cmd: str, timeout: int = 120):
    r = subprocess.run(["adb", "shell", f"su -c \"{cmd}\""], capture_output=True, timeout=timeout)
    return r.stdout.decode(errors="replace")


rt = (ROOT / ".qwen" / "refresh_token.txt").read_text(encoding="utf-8").strip()
print("old RT exp:", exp_iso(rt))

print("--- shared_prefs listing + RefreshToken grep ---")
try:
    print(sh("ls /data/data/org.xbet.client1/shared_prefs/ 2>/dev/null; grep -rao 'RefreshToken[^<]*' /data/data/org.xbet.client1/shared_prefs/ 2>/dev/null | head -c 800", timeout=60))
except Exception as e:
    print("shared_prefs scan failed:", e)

print("--- cache JWT scan ---")
uniq = []
try:
    out = sh("grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /data/data/org.xbet.client1/cache/ 2>/dev/null | head -c 20000000", timeout=240)
    uniq = sorted(set(t for t in out.split() if t.count(".") == 2))
except Exception as e:
    print("cache scan failed:", e)
print(f"unique JWTs on phone: {len(uniq)}")
for t in uniq:
    print("  exp:", exp_iso(t))


def refresh(tok: str, label: str):
    body = json.dumps({"RefreshToken": tok, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(REFRESH_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
        print(f"{label}: Success={data.get('Success')} Error={data.get('Error')}")
        v = data.get("Value") or {}
        if v.get("RefreshToken"):
            print(f"{label}: new RT exp:", exp_iso(v["RefreshToken"]))
    except Exception as e:
        print(f"{label}: EXC {e}")


for i, t in enumerate(uniq):
    refresh(t, f"phone JWT #{i}")
refresh(rt, "old RT")