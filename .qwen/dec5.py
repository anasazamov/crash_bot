import base64, re, subprocess, json, time, urllib.request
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

xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout

def keyset_hex(tag):
    return re.search(tag + r'">([0-9a-f]+)<', xml).group(1)

vks = bytes.fromhex(keyset_hex('value_keyset__'))
kks = bytes.fromhex(keyset_hex('key_keyset__'))
vkey = vks[vks.find(bytes.fromhex('1a20'))+2:][:32]
kkey = kks[kks.find(bytes.fromhex('1240'))+2:][:64]
print('vkey', vkey.hex())
print('kkey', kkey.hex())

# SIV AAD candidates for key names
ad_cands = [b'', b'org.xbet.client1SECURE_SHARED_PREFERENCES',
            b'org.xbet.client1', b'org.xbet.client1SECURE_SHARED_PREFERENCES.xml',
            b'SECURE_SHARED_PREFERENCES']

vals = re.findall(r'<string name="([^"]+)">([^<]+)</string>', xml)
vals = [(n, v) for n, v in vals if not n.startswith('__')]
print('n entries', len(vals))

# First: find which SIV AAD verifies for names
good_ad = None
for ad in ad_cands:
    ok = 0
    for name, val in vals[:5]:
        blob = base64.b64decode(name)[5:]
        pt, verified = siv_decrypt(kkey, blob, ad)
        if verified:
            ok += 1
    if ok >= 3:
        good_ad = ad
        print('SIV AAD verified with', repr(ad), 'ok', ok)
        break
if good_ad is None:
    print('NO SIV AAD verified; trying empty and dumping raw name decryps')
    good_ad = b''

vg = AESGCM(vkey)
now = time.time()
jwts = []
for name_b64, val_b64 in vals:
    # key name
    kblob = base64.b64decode(name_b64)[5:]
    kname, kv = siv_decrypt(kkey, kblob, good_ad)
    try:
        kname_s = kname.decode('utf-8')
    except Exception:
        kname_s = repr(kname)
    # value: AAD candidates
    vblob = base64.b64decode(val_b64)[5:]
    vout = None
    for aad in (name_b64.encode(), kname, b''):
        try:
            vout = vg.decrypt(vblob[:12], vblob[12:], aad)
            break
        except Exception:
            continue
    if vout is None:
        print(repr(kname_s[:40]), '=> VAL FAIL')
        continue
    # strip possible leading type byte
    payload = vout
    if payload and payload[0] < 32 and payload[:1] != b'\x00':
        # maybe type byte; try both
        pass
    txt = None
    for cand in (payload, payload[1:] if len(payload) > 1 else payload):
        try:
            t = cand.decode('utf-8')
            if t.startswith('eyJ') or all(32 <= ord(c) < 127 for c in t[:20]):
                txt = t
                break
        except Exception:
            continue
    if txt is None:
        txt = payload[:60].decode('utf-8', 'replace')
    flag = ''
    if txt.startswith('eyJ'):
        try:
            p = txt.split('.')[1]; p += '=' * (-len(p) % 4)
            e = json.loads(base64.urlsafe_b64decode(p)).get('exp')
            flag = ' exp=%d %s' % (e, 'RT' if e and e > now + 86400 else 'AT/old')
            if e and e > now + 86400:
                jwts.append((e, txt))
        except Exception:
            pass
    print(repr(kname_s[:40]), '=>', txt[:80], flag)

print('=== RT candidates (exp>now+1d):', len(jwts))
jwts.sort(key=lambda x: -x[0])
URL = 'https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
for e, tok in jwts:
    body = json.dumps({'RefreshToken': tok, 'Language': 'uz_UZ'}).encode()
    req = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json'})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print('exp', e, 'ERR', ex); continue
    ok = j.get('Success'); v = j.get('Value') or {}
    print('exp', e, 'Success', ok, 'AT', (v.get('Token') or '')[:40])
    if ok and v.get('RefreshToken'):
        rt = v['RefreshToken']
        open(r'D:\Crash Bot\crash_bot\.qwen\refresh_token.txt', 'w').write(rt)
        p = rt.split('.')[1]; p += '=' * (-len(p) % 4)
        re_ = json.loads(base64.urlsafe_b64decode(p)).get('exp')
        print('SAVED RT exp ISO', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(re_)))
        break
else:
    print('NO RT CANDIDATE WORKED')