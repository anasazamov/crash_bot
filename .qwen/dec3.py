import base64, re, subprocess, itertools
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout

def keyset_key(tag):
    m = re.search(tag + r'">([0-9a-f]+)<', xml)
    ks = bytes.fromhex(m.group(1))
    return ks

vks = keyset_key('value_keyset__')
kks = keyset_key('key_keyset__')
# value key: 32 bytes after 1a20
i = vks.find(bytes.fromhex('1a20'))
vkey = vks[i+2:i+34]
# key keyset: 64 bytes after 1240
j = kks.find(bytes.fromhex('1240'))
kkey = kks[j+2:j+66]

keys = {'vkey': vkey, 'kkey32': kkey[:32], 'kkey_last32': kkey[32:]}
vals = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
vals = [v for v in vals if not v[0].startswith('__')]
print('n vals', len(vals))

found = 0
for name, val in vals[:6]:
    raw = base64.b64decode(val)
    for kn, k in keys.items():
        aes = AESGCM(k)
        for off in (0, 1, 2, 4, 12):
            for aad in (b'', name.encode()):
                # plain ct||tag
                try:
                    pt = aes.decrypt(raw[off:], aad, None)
                    if all(32 <= c < 127 or c in (10, 9) for c in pt[:40]):
                        print(kn, 'off', off, 'aad', aad[:8], '=>', pt[:90])
                        found += 1
                except Exception:
                    pass
                # explicit nonce = first 12 bytes of raw[off:]
                if len(raw) > off + 12 + 16:
                    try:
                        nonce = raw[off:off+12]
                        pt = aes.decrypt(nonce, raw[off+12:-16], aad)
                        if all(32 <= c < 127 or c in (10, 9) for c in pt[:40]):
                            print(kn, 'nonce off', off, '=>', pt[:90])
                            found += 1
                    except Exception:
                        pass
print('found', found)