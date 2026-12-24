import json, base64, time

HAR = r'D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har'
QWEN = r'D:\Crash Bot\crash_bot\.qwen'

har = json.load(open(HAR, encoding='utf-8', errors='replace'))
es = har['log']['entries']
now = time.time()

seen = set()
for e in es:
    u = e['request']['url']
    if 'access_token=' in u and u not in seen:
        seen.add(u)
        tok = u.split('access_token=')[1].split('&')[0]
        parts = tok.split('.')
        if len(parts) >= 2:
            p = parts[1] + '=' * (-len(parts[1]) % 4)
            try:
                d = json.loads(base64.urlsafe_b64decode(p))
            except Exception:
                d = {}
            exp = d.get('exp')
            iso = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(exp)) if exp else '?'
            print('WSS-AT exp=%s %s %s' % (exp, iso, 'VALID' if exp and exp > now else 'EXPIRED'))
            print('  payload80:', json.dumps(d)[:80])

for e in es:
    if e['request']['url'].rstrip('/').endswith('/UserAuth/RefreshToken'):
        pd = e['request'].get('postData', {}).get('text', '')
        print('RT-REQ-BODY:', pd[:160])
        rt = (e['response'].get('content', {}).get('text') or '')[:160]
        print('RT-RESP:', rt)
        break

for f in ['pa', 'pb', 'pc', 'pd']:
    try:
        txt = open(QWEN + '\\' + f + '.txt', encoding='utf-8', errors='replace').read()
        print(f.upper() + ':', txt[:200].replace('\n', ' '))
    except Exception as ex:
        print(f.upper(), 'ERR', ex)

# --- Part 2: full RefreshToken Value extraction + report ---
rep = []
rt_entries = [x for x in es if x['request']['url'].rstrip('/').endswith('/UserAuth/RefreshToken')]
e = rt_entries[0]
v = json.loads(e['response']['content']['text'])['Value']
rep.append('HAR RefreshToken Value keys: %s' % list(v.keys()))

def dec(t):
    p = t.split('.')[1]
    p += '=' * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))

for k, val in v.items():
    if isinstance(val, str) and val.count('.') == 2:
        d = dec(val)
        exp = d.get('exp')
        iso = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(exp)) if exp else '?'
        rep.append('%s: exp=%s %s %s | payload80=%s' % (k, exp, iso,
                   'VALID' if exp and exp > now else 'EXPIRED', json.dumps(d)[:80]))
        rep.append('  FULL_%s=%s' % (k.upper(), val))
    else:
        rep.append('%s = %s' % (k, str(val)[:60]))
rep.append('HAR RT request body (first 200): ' + e['request'].get('postData', {}).get('text', '')[:200])
rep.append('')
rep.append('Probe results:')
for f, label in [('pa', 'RefreshToken {}'), ('pb', 'RefreshToken {Language}'),
                 ('pc', 'Registration {}'), ('pd', 'Guest {}')]:
    try:
        txt = open(QWEN + '\\' + f + '.txt', encoding='utf-8', errors='replace').read()
        rep.append('%s -> %s' % (label, txt[:200].replace('\n', ' ') or '(empty body)'))
    except Exception as ex:
        rep.append('%s -> ERR %s' % (label, ex))
rep.append('')
rep.append('Phone JWT hunt: NO plaintext eyJ* JWT found in /data/data/org.xbet.client1 '
           '(shared_prefs, databases, files, cache, app_webview all grepped). Only hit: '
           '"eyJ" substring in appsflyer-data.xml (short base64 blob, not a JWT). '
           'SECURE_SHARED_PREFERENCES*.xml exist; tokens likely encrypted or memory-only.')
rep.append('HAR auth endpoints (21 hits): Account/v1/Mb/Register/GetRegistrationFields (200), '
           'UserAuth/RefreshToken (200), authenticator/api/v2/registration/partner-permission-info (200), '
           'games-frame authorization/MinMax/ByAccount (200), wss notification-service?access_token= (101), '
           'wss crash socket (101), CDN auth.popup assets.')
open(QWEN + '\\auth_probe_report.md', 'w', encoding='utf-8').write('\n'.join(rep))
print('REPORT WRITTEN')
print('\n'.join(rep[:12]))