import json

HAR = r'D:\Crash Bot\crash_bot\HTTPToolkit_2026-12-22_16-00.har'
OUT = r'D:\Crash Bot\crash_bot\.qwen\har_facts.txt'

h = json.load(open(HAR, encoding='utf-8'))
out = []
for e in h['log']['entries']:
    req = e['request']
    url = req['url']
    if 'UserAuth/RefreshToken' in url:
        out.append('=== POST /UserAuth/RefreshToken ===')
        out.append('METHOD: ' + req['method'])
        out.append('URL: ' + url)
        out.append('--- REQUEST HEADERS (cap 20) ---')
        for hd in req.get('headers', [])[:20]:
            out.append(hd['name'] + ': ' + hd.get('value', ''))
        pd = req.get('postData', {})
        txt = pd.get('text', '')
        out.append('--- REQUEST BODY (postData) ---')
        out.append(txt if len(txt) < 1500 else txt[:800])
        ct = e.get('response', {}).get('content', {}).get('text', '')
        out.append('--- RESPONSE BODY (first 800 chars) ---')
        out.append(ct[:800])
        out.append('')
    if 'sockets/crash' in url:
        out.append('=== WS REQUEST URL (full, verbatim) ===')
        out.append(url)
        out.append('')

open(OUT, 'w', encoding='utf-8').write('\n'.join(out))
print('wrote', OUT, 'lines:', len(out))