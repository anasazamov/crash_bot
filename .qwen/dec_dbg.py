import base64, re, subprocess
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
m = re.search(r'value_keyset__">([0-9a-f]+)<', xml)
ks = bytes.fromhex(m.group(1))
i = ks.find(bytes.fromhex('1a20'))
key = ks[i+2:i+34]
aes = AESGCM(key)
vals = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
v = [x for x in vals if not x[0].startswith('__')][0]
raw = base64.b64decode(v[1])
print('rawlen', len(raw), raw[:8].hex())
for label, data, aad in [
    ('raw[1:] aad=""', raw[1:], b''),
    ('raw[1:] aad=name', raw[1:], v[0].encode()),
    ('raw aad=""', raw, b''),
    ('raw[:-16] aad=""', raw[:-16], b''),
    ('raw[1:-16] aad=""', raw[1:-16], b''),
]:
    try:
        pt = aes.decrypt(data, aad, None)
        print(label, 'OK:', pt[:100])
    except Exception as e:
        print(label, 'fail:', str(e)[:80])