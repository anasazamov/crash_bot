import subprocess, re

def cat(path):
    out = subprocess.run(['adb', 'shell', f'su -c cat\\ {path}'], capture_output=True, timeout=60)
    return out.stdout.decode(errors='replace')

for name in ('org.xbet.client1SECURE_SHARED_PREFERENCES.xml',
             'org.xbet.client1UNSECURE_SHARED_PREFERENCES.xml'):
    txt = cat('/data/data/org.xbet.client1/shared_prefs/' + name)
    print('==', name, 'bytes', len(txt))
    # print keys and value prefixes for token-ish entries
    for m in re.finditer(r'<string name="([^"]+)"[^>]*>([^<]{0,100})', txt):
        k, v = m.group(1), m.group(2)
        if re.search(r'token|auth|jwt|refresh', k, re.I) or v.startswith('eyJ') or v.startswith('ZXlK'):
            print(' KEY', k, '=>', v[:90])