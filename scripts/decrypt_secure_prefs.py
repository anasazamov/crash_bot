"""Decrypt org.xbet.client1SECURE_SHARED_PREFERENCES.xml from the phone.

androidx EncryptedSharedPreferences layout (per Tink):
  - every blob: 5-byte prefix (0x01 || keyID[4]) then payload
  - name (AES-SIV): SIV tag(16, prepended) || ciphertext, AAD = prefs file name
  - value (AES-GCM): IV(12) || ct || tag(16), AAD = full stored name blob
  - decrypted value: int32 type || int32 len || UTF-8 bytes
Writes decrypted map to .qwen/secure_prefs_decrypted.json
"""
from __future__ import annotations

import base64
import json
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PKG = "org.xbet.client1"
PREF_NAME = f"{PKG}SECURE_SHARED_PREFERENCES"
PREF = f"/data/data/{PKG}/shared_prefs/{PREF_NAME}.xml"
OUT = Path(__file__).resolve().parents[1] / ".qwen" / "secure_prefs_decrypted.json"


def get_keys(xml_text: str):
    m_siv = re.search(r"1240([0-9a-f]{128})", xml_text)
    m_gcm = re.search(r"1a20([0-9a-f]{64})", xml_text)
    if not m_siv or not m_gcm:
        raise RuntimeError("could not locate AES-SIV / AES-GCM keysets in XML")
    return bytes.fromhex(m_siv.group(1)), bytes.fromhex(m_gcm.group(1))


def main() -> int:
    out = subprocess.run(["adb", "shell", f"su -c 'cat {PREF}'"],
                         capture_output=True, timeout=60)
    if out.returncode != 0:
        print("ERROR pulling prefs:", out.stderr.decode(errors="replace")[:200])
        return 1
    xml_text = out.stdout.decode("utf-8", errors="replace")
    siv_key, gcm_key = get_keys(xml_text)

    from cryptography.hazmat.primitives.ciphers.aead import AESSIV, AESGCM
    siv = AESSIV(siv_key)
    gcm = AESGCM(gcm_key)

    root = ET.fromstring(xml_text)
    entries = [e for e in root.iter("string")
               if not (e.get("name") or "").startswith("__androidx_security")]

    # find working AAD for names among plausible file-name strings
    aad_candidates = [PREF_NAME.encode(), (PREF_NAME + ".xml").encode(), b""]
    decrypted: dict[str, str] = {}
    used_aad = None
    for aad in aad_candidates:
        decrypted = {}
        ok = 0
        for node in entries:
            name_b = base64.b64decode(node.get("name"))
            val_b = base64.b64decode(node.text or "")
            try:
                nb = name_b[5:]  # strip Tink prefix
                # SIV tag prepended -> move to end for PyCA
                key = siv.decrypt(nb[21:] + nb[5:21], [aad]).decode()
                vb = val_b[5:]
                raw = gcm.decrypt(vb[:12], vb[12:], name_b)
                _t, ln = struct.unpack(">ii", raw[:8])
                val = raw[8:8 + ln].decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                continue
            decrypted[key] = val
            ok += 1
        if ok > len(decrypted) * 0 + 5:  # got a meaningful number
            used_aad = aad
            break

    if not decrypted:
        print("ERROR: decryption failed for all AAD candidates")
        return 1

    OUT.write_text(json.dumps(decrypted, indent=2), encoding="utf-8")
    print(f"decrypted {len(decrypted)} entries (AAD={used_aad!r}) -> {OUT}")
    for k in sorted(decrypted):
        v = decrypted[k]
        print(f"  {k} = {v[:100]}{'...' if len(v) > 100 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())