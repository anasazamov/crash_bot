import json, subprocess, urllib.request

def doh(url):
    req = urllib.request.Request(url, headers={'accept': 'application/dns-json'})
    d = json.load(urllib.request.urlopen(req, timeout=10))
    return d.get('Answer') or []

try:
    a1 = doh('https://dns.google/resolve?name=1xbet.com&type=A')
    g = [x.get('data') for x in a1 if x.get('type') == 1][:5]
except Exception as e:
    g = f'ERR {e}'
try:
    a2 = doh('https://cloudflare-dns.com/dns-query?name=1xbet.com&type=A')
    c = [x.get('data') for x in a2 if x.get('type') == 1][:5]
except Exception as e:
    c = f'ERR {e}'
print('google DoH:', g)
print('cloudflare DoH:', c)

ip = None
for lst in (g, c):
    if isinstance(lst, list) and lst:
        ip = lst[0]
        break
print('chosen IP:', ip)

if ip:
    r = subprocess.run(['curl', '-s', '-m', '20', '--resolve', f'1xbet.com:443:{ip}',
                        'https://1xbet.com', '-o', r'D:\Crash Bot\crash_bot\.qwen\resolve_test.html',
                        '-w', '%{http_code} %{size_download}'], capture_output=True, text=True)
    print('resolve test:', r.stdout.strip() or r.stderr.strip()[:100])
    try:
        html = open(r'D:\Crash Bot\crash_bot\.qwen\resolve_test.html', encoding='utf-8', errors='ignore').read()
        low = html.lower()
        print('html len:', len(html), '| crash markers:', low.count('crash'), '| 1xbet:', low.count('1xbet'))
    except Exception as e:
        print('read err', e)
    # also test the app's own IP directly
    r2 = subprocess.run(['curl', '-s', '-m', '20', '--resolve', f'1xbet.com:443:94.241.188.54',
                         'https://1xbet.com', '-o', r'D:\Crash Bot\crash_bot\.qwen\resolve_test2.html',
                         '-w', '%{http_code} %{size_download}'], capture_output=True, text=True)
    print('app-IP resolve test:', r2.stdout.strip() or r2.stderr.strip()[:100])