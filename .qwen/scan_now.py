import base64, json, re, subprocess, time
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

def enc(key, block):
    return Cipher(algorithms.AES(key), modes.ECB()).encryptor().update(block)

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
    K1 = shl(L); K2 = shl(K1)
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

def dbl(b):
    n = int.from_bytes(b, 'big'); msb = n >> 127
    n = (n << 1) & ((1 << 128) - 1)
    return (n ^ 0x87 if msb else n).to_bytes(16, 'big')

def s2v(k1, ad, pt):
    d = xor(dbl(cmac(k1, b'\x00'*16)), cmac(k1, ad))
    if len(pt) >= 16:
        t = pt[:-16] + xor(pt[-16:], d)
    else:
        t = xor(dbl(d), pt + b'\x80' + b'\x00'*(15-len(pt)))
    return cmac(k1, t)

def siv_decrypt(key64, blob, ad):
    k1, k2 = key64[:32], key64[32:]
    v, ct = blob[:16], blob[16:]
    q = bytearray(v); q[8] &= 0x7f; q[12] &= 0x7f
    dec = Cipher(algorithms.AES(k2), modes.CTR(bytes(q))).decryptor()
    pt = dec.update(ct) + dec.finalize()
    return pt, s2v(k1, ad, pt) == v

def adb(cmd, timeout=60):
    return subprocess.run(['adb', 'shell', f"su -c \"{cmd}\""],
                          capture_output=True, text=True, timeout=timeout).stdout

JWT = re.compile(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+')
now = time.time()

def report(src, text):
    for tok in JWT.findall(text):
        try:
            p = tok.split('.')[1]; p += '=' * (-len(p) % 4)
            e = json.loads(base64.urlsafe_b64decode(p)).get('exp')
        except Exception:
            e = None
        tag = 'FUTURE' if e and e > now else 'past'
        print(f'{src}: exp={e} {tag} {tok[:36]}')

# 1) targeted plaintext greps
for d in ['shared_prefs', 'app_webview', 'files', 'databases', 'cache/WebView']:
    out = adb(f"grep -rhoa 'eyJ[A-Za-z0-9_-]*[.][A-Za-z0-9_-]*[.][A-Za-z0-9_-]*' /data/data/org.xbet.client1/{d}/ 2>/dev/null")
    print(f'--- grep {d}: {len(JWT.findall(out))} hits')
    report(d, out)

# 2) dec5-style decryption of ALL encrypted prefs (SIV names + GCM values)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

listing = adb('ls /data/data/org.xbet.client1/shared_prefs/').split()
for fn in listing:
    if not fn.endswith('.xml'):
        continue
    body = adb(f'cat /data/data/org.xbet.client1/shared_prefs/{fn}')
    kks_m = re.search(r'key_keyset__">([0-9a-f]+)<', body)
    vks_m = re.search(r'value_keyset__">([0-9a-f]+)<', body)
    if not (kks_m and vks_m):
        continue
    kks = bytes.fromhex(kks_m.group(1))
    vks = bytes.fromhex(vks_m.group(1))
    kkey = kks[kks.find(bytes.fromhex('1240'))+2:][:64]
    vkey = vks[vks.find(bytes.fromhex('1a20'))+2:][:32]
    vg = AESGCM(vkey)
    prefs_name = fn[:-4]
    good_ad = None
    for ad in (prefs_name.encode(), b'', b'org.xbet.client1'):
        ok = 0
        for name, _ in re.findall(r'<string name="([^"]+)">([^<]+)</string>', body)[:5]:
            if name.startswith('__'):
                continue
            try:
                _, v = siv_decrypt(kkey, base64.b64decode(name)[5:], ad)
                ok += v
            except Exception:
                pass
        if ok >= 3:
            good_ad = ad
            break
    if good_ad is None:
        good_ad = b''
    print(f'--- prefs {fn} (AAD={good_ad!r})')
    for name_b64, val_b64 in re.findall(r'<string name="([^"]+)">([^<]+)</string>', body):
        if name_b64.startswith('__'):
            continue
        try:
            kname, kv = siv_decrypt(kkey, base64.b64decode(name_b64)[5:], good_ad)
            vblob = base64.b64decode(val_b64)[5:]
            vout = None
            for aad in (name_b64.encode(), kname, b''):
                try:
                    vout = vg.decrypt(vblob[:12], vblob[12:], aad)
                    break
                except Exception:
                    continue
            if vout is None:
                continue
            txt = vout.decode('utf-8', 'replace')
        except Exception:
            continue
        if 'eyJ' in txt:
            report(f'{fn}:{kname.decode("utf-8", "replace")[:24]}', txt)
print('scan done')