import base64, json, subprocess, time

now = time.time()
cmds = {
 'de': "su -c \"grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /data/user_de/0/org.xbet.client1/ 2>/dev/null | sort -u\"",
 'ce_other': "su -c \"ls /data/user/0/ ; grep -rhoa 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /data/user/0/org.xbet.client1_ce/ 2>/dev/null | sort -u\"",
 'sdcard_all': "su -c \"grep -rhoa --include='*.json' --include='*.xml' --include='*.txt' --include='*.dat' 'eyJ[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /sdcard/ 2>/dev/null | sort -u | head -50\"",
}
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
        exp = pl.get('exp')
        f = lambda v: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(v)) if v else '?'
        tag = 'LONG' if exp and exp > now + 86400 else 'short/old'
        print(' ', tag, 'exp', f(exp), 'keys', sorted(pl.keys())[:8], 'len', len(t))
        if tag == 'LONG' and 'RefreshToken' not in raw[:0]:
            open(rf'D:\Crash Bot\crash_bot\.qwen\rt_{name}.txt', 'w').write(t)