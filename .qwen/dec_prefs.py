import base64, re, subprocess, json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout

m = re.search(r'name="__androidx_security_crypto_encrypted_prefs_value_keyset__">([0-9a-f]+)<', xml)
ks = bytes.fromhex(m.group(1))
# find 1a20 (length-delimited 32 bytes) after AesGcmKey type string
i = ks.find(bytes.fromhex('1a20'))
key = ks[i+2:i+34]
print('aes key:', key.hex())

entries = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
aes = AESGCM(key)
for name, val in entries:
    if name.startswith('__'):
        continue
    raw = base64.b64decode(val)
    for variant in (raw[1:], raw):
        for aad in (b'', name.encode()):
            try:
                pt = aes.decrypt(variant, aad, None)
                s = pt.decode('utf-8')
                if s.startswith('{') or s.startswith('eyJ') or len(s) > 5:
                    print(name[:20], '=>', s[:120])
                break
            except Exception:
                continue