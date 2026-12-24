import base64, json, time, urllib.request, re

now = time.time()
lines = open(r'D:\Crash Bot\crash_bot\.qwen\disk_jwts.txt', encoding='utf-8', errors='replace').read().splitlines()
print('raw jwt lines', len(lines))

def exp_of(tok):
    try:
        p = tok.split('.')[1]; p += '=' * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get('exp')
    except Exception:
        return None

seen = {}
for ln in lines:
    ln = ln.strip()
    # strip possible file: prefix from grep -r
    if ':' in ln and ln.split(':', 1)[0].startswith('/'):
        ln = ln.split(':', 1)[1]
    ln = ln.strip()
    if not ln.startswith('eyJ'):
        continue
    e = exp_of(ln)
    if ln not in seen or (e or 0) > (seen[ln] or 0):
        seen[ln] = e

print('unique JWTs', len(seen))
rt = []
for tok, e in seen.items():
    tag = 'RT' if e and e > now + 86400 else 'AT/old'
    print('exp', e, tag, 'len', len(tok), tok[:40])
    if e and e > now + 86400:
        rt.append((e, tok))

rt.sort(key=lambda x: -x[0])
print('=== RT candidates', len(rt))
URL = 'https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
for e, tok in rt:
    body = json.dumps({'RefreshToken': tok, 'Language': 'uz_UZ'}).encode()
    req = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json'})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print('exp', e, 'ERR', ex); continue
    ok = j.get('Success'); v = j.get('Value') or {}
    print('exp', e, 'Success', ok, 'AT', (v.get('Token') or '')[:40])
    if ok and v.get('RefreshToken'):
        nrt = v['RefreshToken']
        open(r'D:\Crash Bot\crash_bot\.qwen\refresh_token.txt', 'w').write(nrt)
        ne = exp_of(nrt)
        print('SAVED RT exp ISO', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ne)))
        break
else:
    print('NO DISK RT CANDIDATE WORKED')