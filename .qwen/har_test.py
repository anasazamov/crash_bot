import json, re, time, base64, urllib.request

s = open(r'D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har', encoding='utf-8', errors='replace').read()
toks = sorted(set(re.findall(r'eyJ[A-Za-z0-9_\-\.]{80,}', s)))

def exp_of(tok):
    try:
        p = tok.split('.')[1]
        p += '=' * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get('exp')
    except Exception:
        return None

now = time.time()
good = []
for t in toks:
    e = exp_of(t)
    print('exp', e, 'len', len(t), t[:30])
    if e and e > now + 86400:
        good.append((e, t))

URL = 'https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
for e, tok in good:
    body = json.dumps({'RefreshToken': tok, 'Language': 'uz_UZ'}).encode()
    req = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.loads(r.read().decode())
    except Exception as ex:
        print('exp', e, 'ERR', ex)
        continue
    ok = j.get('Success')
    val = j.get('Value') or {}
    print('exp', e, 'Success', ok, 'AT:', (val.get('Token') or '')[:60])
    if ok and val.get('RefreshToken'):
        rt = val['RefreshToken']
        with open(r'D:\Crash Bot\crash_bot\.qwen\refresh_token.txt', 'w') as f:
            f.write(rt)
        print('SAVED RT exp ISO:', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(exp_of(rt) or e)))
        break
else:
    print('NO HAR CANDIDATE WORKED')