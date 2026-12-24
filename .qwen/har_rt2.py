import json, base64, time, urllib.request

h = json.load(open(r'D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har',
                   encoding='utf-8', errors='replace'))
e = [x for x in h['log']['entries'] if 'RefreshToken' in x['request']['url']][0]
sent = json.loads(e['request']['postData']['text'])['RefreshToken']
resp = json.loads(e['response']['content']['text'])
rt = resp['Value']['RefreshToken']

def ex(t):
    p = t.split('.')[1]
    p += '=' * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p)).get('exp')

print('sent exp', ex(sent))
print('resp RT exp', ex(rt))

body = json.dumps({'RefreshToken': rt, 'Language': 'uz_UZ'}).encode()
req = urllib.request.Request('https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken',
                             data=body, headers={'Content-Type': 'application/json'})
j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
print('Success', j.get('Success'))
v = j.get('Value') or {}
print('AT', (v.get('Token') or '')[:60])
if j.get('Success'):
    open(r'D:\Crash Bot\crash_bot\.qwen\refresh_token.txt', 'w').write(v['RefreshToken'])
    print('SAVED exp ISO', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ex(v['RefreshToken']))))