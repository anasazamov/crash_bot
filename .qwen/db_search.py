import subprocess, re, base64, json, time

def pull(path):
    return subprocess.run(['adb', 'exec-out', 'su', '-c', 'cat ' + path],
                          capture_output=True).stdout

db = pull('/data/data/org.xbet.client1/databases/onexdatabase.name')
wal = pull('/data/data/org.xbet.client1/databases/onexdatabase.name-wal')
print('db bytes', len(db), 'wal bytes', len(wal))

def find_jwts(data):
    res = set()
    # ASCII JWT
    for m in re.finditer(rb'eyJ[A-Za-z0-9_-]{5,}(?:\.[A-Za-z0-9_-]+){1,2}', data):
        res.add(m.group().decode('latin1'))
    # UTF-16LE JWT: each char followed by 0x00
    for m in re.finditer(rb'e\x00y\x00J\x00(?:[A-Za-z0-9_.\-]\x00){10,}', data):
        try:
            res.add(m.group().decode('utf-16-le'))
        except Exception:
            pass
    return res

allj = find_jwts(db) | find_jwts(wal)
print('unique JWTs in db/wal:', len(allj))
now = time.time()
for t in sorted(allj, key=len, reverse=True)[:20]:
    e = None
    try:
        p = t.split('.')[1]; p += '=' * (-len(p) % 4)
        e = json.loads(base64.urlsafe_b64decode(p)).get('exp')
    except Exception:
        pass
    tag = 'RT' if e and e > now + 86400 else 'other'
    print('exp', e, tag, 'len', len(t), t[:44])