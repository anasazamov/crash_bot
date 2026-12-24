import subprocess, base64, re, struct, xml.etree.ElementTree as ET
from cryptography.hazmat.primitives.ciphers.aead import AESSIV, AESGCM

x = subprocess.run(["adb", "shell", "su -c 'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'"],
                   capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
siv = bytes.fromhex(re.search(r"1240([0-9a-f]{128})", x).group(1))
gcm = bytes.fromhex(re.search(r"1a20([0-9a-f]{64})", x).group(1))
root = ET.fromstring(x)
FILE = b"org.xbet.client1SECURE_SHARED_PREFERENCES"
n = [e for e in root.iter("string") if not (e.get("name") or "").startswith("__")][0]
name, val = n.get("name"), n.text
nb, vb = base64.b64decode(name), base64.b64decode(val)
pkey = AESSIV(siv).decrypt(nb[5:], [FILE])
print("plaintext key:", pkey)
aad = name.encode()  # base64 string of encrypted key, per androidx source
for label, iv, ct in (("prefix+iv", vb[5:17], vb[17:]), ("noprefix-iv", vb[:12], vb[12:]), ("prefix-noiv", b"", vb[5:])):
    try:
        v = AESGCM(gcm).decrypt(iv, ct, aad)
        t, ln = struct.unpack(">ii", v[:8])
        print("GCM OK", label, "type", t, "len", ln, "->", v[8:8+ln][:100])
    except Exception as e:
        print("GCM fail", label, type(e).__name__)