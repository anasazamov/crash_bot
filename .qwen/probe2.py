import subprocess, json, urllib.request

r = subprocess.run(['curl', '-sk', '-m', '15', 'https://94.241.188.54/', '-o', 'NUL',
                    '-w', '%{http_code} %{size_download}'], capture_output=True, text=True)
print('no-SNI TLS to 94.241.188.54:', r.stdout.strip() or ('ERR ' + r.stderr.strip()[:90]))

def doh(name, typ):
    url = f'https://cloudflare-dns.com/dns-query?name={name}&type={typ}'
    req = urllib.request.Request(url, headers={'accept': 'application/dns-json'})
    d = json.load(urllib.request.urlopen(req, timeout=10))
    return [(x.get('type'), x.get('data')) for x in (d.get('Answer') or [])][:6]

try:
    print('PTR 94.241.188.54:', doh('54.188.241.94.in-addr.arpa', 'PTR'))
except Exception as e:
    print('PTR ERR', e)
for h in ('feed.1xbet.com', 'api.1xbet.com', 'stats.1xbet.com'):
    try:
        print(h, doh(h, 'A'))
    except Exception as e:
        print(h, 'ERR', e)