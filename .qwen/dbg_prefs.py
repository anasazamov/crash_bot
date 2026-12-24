import base64, re, subprocess, time
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
print('xml len', len(xml))
m = re.search(r'name="__androidx_security_crypto_encrypted_prefs_value_keyset__">([0-9a-f]+)<', xml)
ks = bytes.fromhex(m.group(1))
i = ks.find(bytes.fromhex('1a20'))
key = ks[i+2:i+34]
aes = AESGCM(key)
entries = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
now = time.time()
for name, val in entries:
    if name.startswith('__'):
        continue
    raw = base64.b64decode(val)
    for variant in (raw[1:], raw):
        for aad in (b'', name.encode()):
            try:
                s = aes.decrypt(variant, aad, None).decode('utf-8')
                break
            except Exception:
                continue
        else:
            continue
        if 'eyJ' in s:
            for tok in re.findall(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', s):
                try:
                    p = tok.split('.')[1]; p += '=' * (-len(p) % 4)
                    e = json_e = __import__('json').loads(base64.urlsafe_b64decode(p)).get('exp')
                except Exception:
                    e = None
                print(name[:16], 'JWT exp', e, 'future' if e and e > now else 'past', tok[:40])
        else:
            print(name[:16], '=>', s[:80].replace('\n', ' '))