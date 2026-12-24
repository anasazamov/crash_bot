import base64, re, subprocess
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
m = re.search(r'value_keyset__">([0-9a-f]+)<', xml)
vks = bytes.fromhex(m.group(1))
i = vks.find(bytes.fromhex('1a20'))
vkey = vks[i+2:i+34]
vg = AESGCM(vkey)

vals = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
vals = [v for v in vals if not v[0].startswith('__')]

def try_dec(data, aad):
    for off in (0, 1):
        for tagpos in ('last', 'first'):
            d = data[off:]
            if tagpos == 'last':
                ct, tag = d[:-16], d[-16:]
            else:
                tag, ct = d[:16], d[16:]
            try:
                return vg.decrypt_with_tag(ct, tag, aad) if hasattr(vg, 'decrypt_with_tag') else None
            except Exception:
                pass
    return None

# cryptography AESGCM has no decrypt_with_tag; use decrypt on ct||tag only.
# So instead: try name with GCM where stored = ct||tag
names = {}
for name, val in vals:
    raw = base64.b64decode(name)
    for off in (0, 1):
        for aad in (b'', val.encode()[:0] or b''):
            try:
                pt = vg.decrypt(raw[off:], aad, None)
                names[name] = pt.decode('utf-8')
                break
            except Exception:
                continue
        if name in names:
            break
    else:
        names[name] = None

print('names decrypted:', sum(1 for v in names.values() if v))
for name, val in vals:
    kn = names.get(name)
    raw = base64.b64decode(val)
    out = None
    for aad in (b'', (kn or '').encode()):
        for off in (0, 1):
            try:
                out = vg.decrypt(raw[off:], aad, None)
                break
            except Exception:
                continue
        if out:
            break
    print(repr(kn), '=>', (out[:100] if out else 'FAIL'))