import base64, re, subprocess
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def enc(key, block):
    e = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return e.update(block) + e.finalize()

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def cmac(key, data):
    L = enc(key, b'\x00'*16)
    def shl(x):
        val = (int.from_bytes(x, 'big') << 1) & ((1 << 128) - 1)
        out = val.to_bytes(16, 'big')
        if x[0] & 0x80:
            out = xor(out, b'\x00'*15 + b'\x87')
        return out
    K1 = shl(L)
    K2 = shl(K1)
    n = max(1, (len(data) + 15) // 16)
    complete = (len(data) % 16 == 0 and len(data) > 0)
    last = data[(n-1)*16:]
    if complete:
        last = xor(last, K1)
    else:
        last = last + b'\x80' + b'\x00'*(16-len(last)-1)
        last = xor(last, K2)
    x = b'\x00'*16
    for i in range(n-1):
        x = enc(key, xor(data[i*16:(i+1)*16], x))
    return enc(key, xor(last, x))

def s2v(k1, k2, data):
    out = bytearray(cmac(k2, data))
    out[15] &= 0x7F
    return bytes(out)

def aes_siv_decrypt(key64, ct, aad):
    k1, k2 = key64[:32], key64[32:]
    tag, body = ct[:16], ct[16:]
    n = bytearray(s2v(k1, k2, tag))
    n[15] |= 0x01
    return Cipher(algorithms.AES(k1), modes.CTR(bytes(n))).decryptor().update(body)

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
m = re.search(r'value_keyset__">([0-9a-f]+)<', xml)
vks = bytes.fromhex(m.group(1))
i = vks.find(bytes.fromhex('1a20'))
vkey = vks[i+2:i+34]
m2 = re.search(r'key_keyset__">([0-9a-f]+)<', xml)
kks = bytes.fromhex(m2.group(1))
j = kks.find(bytes.fromhex('1240'))
kkey = kks[j+2:j+66]
print('vkey', vkey.hex()[:12], 'kkey', kkey.hex()[:12])

vg = AESGCM(vkey)
vals = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
for name, val in vals:
    if name.startswith('__'):
        continue
    try:
        kname = aes_siv_decrypt(kkey, base64.b64decode(name), b'').decode('utf-8', 'replace')
    except Exception:
        kname = 'ERR'
    raw = base64.b64decode(val)
    out = None
    for data in (raw[1:], raw):
        for aad in (b'', kname.encode(), name.encode()):
            try:
                out = vg.decrypt(data, aad, None)
                break
            except Exception:
                continue
        if out:
            break
    print(repr(kname), '=>', (out[:110] if out else 'FAIL'))