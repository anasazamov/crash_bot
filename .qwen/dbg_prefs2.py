import base64, re, subprocess, time, json
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

listing = subprocess.run(['adb', 'shell', 'su', '-c',
    'ls /data/data/org.xbet.client1/shared_prefs/'],
    capture_output=True, text=True).stdout.split()
xmls = ''
for fn in listing:
    if not fn.endswith('.xml'):
        continue
    body = subprocess.run(['adb', 'shell', 'su', '-c',
        f'cat /data/data/org.xbet.client1/shared_prefs/{fn}'],
        capture_output=True, text=True).stdout
    xmls += f'===FILE=== {fn}\n{body}\n'
now = time.time()
for chunk in xmls.split('===FILE===')[1:]:
    fname, _, body = chunk.partition('\n')
    print(fname.strip())
    ks_m = re.search(r'keyset__">([0-9a-f]+)<', body)
    if not ks_m:
        continue
    try:
        ks = bytes.fromhex(ks_m.group(1))
    except ValueError:
        continue
    i = ks.find(bytes.fromhex('1a20'))
    if i < 0:
        continue
    aes = AESGCM(ks[i+2:i+34])
    for name, val in re.findall(r'<string name="([^"]+)">([^<]+)</string>', body):
        if name.startswith('__'):
            continue
        try:
            raw = base64.b64decode(val)
        except Exception:
            continue
        pt = None
        for variant in (raw[1:], raw):
            for aad in (b'', name.encode()):
                try:
                    pt = aes.decrypt(variant, aad, None)
                    break
                except Exception:
                    pass
            if pt is not None:
                break
        if pt is None:
            print('  ', name[:24], 'DECRYPT-FAIL')
            continue
        s = pt.decode('utf-8', 'replace')
        toks = re.findall(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', s)
        if toks:
            for tok in toks:
                try:
                    p = tok.split('.')[1]; p += '=' * (-len(p) % 4)
                    e = json.loads(base64.urlsafe_b64decode(p)).get('exp')
                except Exception:
                    e = None
                tag = 'FUTURE' if e and e > now else 'past'
                print('  ', name[:24], 'JWT exp', e, tag)
        else:
            print('  ', name[:24], '=>', s[:70].replace('\n', ' '))