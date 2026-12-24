import base64, json, subprocess, time

# 1) full app-data recursive grep (long timeout), plus 2) external files
cmds = {
 'appdata_all': "su -c \"grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /data/data/org.xbet.client1/ 2>/dev/null | sort -u\"",
 'sdcard': "su -c \"grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /sdcard/Android/data/org.xbet.client1/ 2>/dev/null | sort -u\"",
}
now = time.time()
for name, c in cmds.items():
    try:
        out = subprocess.run(['adb', 'shell', c], capture_output=True, timeout=240)
    except subprocess.TimeoutExpired:
        print(name, 'TIMEOUT'); continue
    raw = out.stdout.decode(errors='replace')
    toks = sorted(set(t.strip() for t in raw.splitlines() if t.strip().startswith('eyJ')))
    print(f'== {name}: {len(toks)} unique')
    for t in toks:
        try:
            p = t.split('.')[1]; p += '=' * (-len(p) % 4)
            pl = json.loads(base64.urlsafe_b64decode(p))
        except Exception:
            continue
        exp = pl.get('exp'); iat = pl.get('iat')
        f = lambda v: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(v)) if v else '?'
        tag = 'LONG' if exp and exp > now + 86400 else 'short/old'
        print(' ', tag, 'iat', f(iat), 'exp', f(exp), 'len', len(t))
        if exp and exp > now + 86400:
            open(r'D:\Crash Bot\crash_bot\.qwen\rt_candidate.txt', 'w').write(t)
            print('  SAVED to rt_candidate.txt')