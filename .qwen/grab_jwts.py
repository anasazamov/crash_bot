import base64, json, subprocess, time

cmd = ['adb', 'shell',
       "su -c \"grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' "
       "/data/data/org.xbet.client1/shared_prefs/ /data/data/org.xbet.client1/files/ "
       "/data/data/org.xbet.client1/cache/ /data/data/org.xbet.client1/databases/ "
       "/data/data/org.xbet.client1/app_webview/ 2>/dev/null\""]
out = subprocess.run(cmd, capture_output=True, timeout=180)
raw = out.stdout.decode(errors='replace')
toks = sorted(set(t.strip() for t in raw.splitlines() if t.strip().startswith('eyJ')))
open(r'D:\Crash Bot\crash_bot\.qwen\today_jwts.txt', 'w').write('\n'.join(toks))
print('raw bytes', len(out.stdout), 'unique', len(toks))
now = time.time()
for t in toks:
    try:
        p = t.split('.')[1]; p += '=' * (-len(p) % 4)
        pl = json.loads(base64.urlsafe_b64decode(p))
    except Exception as e:
        print('decode err', e); continue
    exp = pl.get('exp'); iat = pl.get('iat')
    f = lambda v: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(v)) if v else '?'
    print('len', len(t), 'iat', iat, f(iat), 'exp', exp, f(exp), 'future>1d' if exp and exp > now + 86400 else 'SHORT/OLD', t[:60])