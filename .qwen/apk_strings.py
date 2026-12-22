import re, collections

data = open(r'D:\Crash Bot\crash_bot\.qwen\app.apk', 'rb').read()
print('apk size MB:', len(data) // 1048576)

hosts = collections.Counter()
for pat in (rb'https?://([a-zA-Z0-9.\-]+)', rb'wss?://([a-zA-Z0-9.\-]+)'):
    for m in re.finditer(pat, data):
        h = m.group(1).decode('ascii', 'ignore').lower().rstrip('.')
        if h:
            hosts[h] += 1
# bare hostnames containing bet/1xbet
for m in re.finditer(rb'(?<![a-zA-Z0-9.])([a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)+)(?![a-zA-Z0-9.])', data):
    h = m.group(1).decode('ascii', 'ignore').lower()
    if ('1xbet' in h or 'bet' in h) and h.count('.') >= 1:
        hosts[h] += 1

print('--- hosts by frequency (top 40) ---')
for h, c in hosts.most_common(40):
    print(f'{c:5d}  {h}')

ips = collections.Counter()
for m in re.finditer(rb'\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b', data):
    s = m.group(1)
    p = s.split(b'.')
    if all(0 <= int(x) <= 255 for x in p):
        ips[s.decode()] += 1
print('--- IPv4 literals (top 20) ---')
for ip, c in ips.most_common(20):
    print(f'{c:5d}  {ip}')

print('app-IP 94.241.188.54 occurrences:', ips.get('94.241.188.54', 0))

# DoH / DNS / QUIC related strings
pat = re.compile(rb'[ -~]{6,110}', re.ASCII)
special = set()
for m in pat.finditer(data):
    s = m.group().decode()
    ls = s.lower()
    if ('dns-query' in ls) or ('doh' in ls and 'dns' in ls) or ('quic' in ls) or (' h3' in ls) or ('h3-' in ls) or ls.startswith('h3,'):
        special.add(s.strip()[:100])
print('--- doh/dns/quic/h3 strings (cap 20) ---')
for s in sorted(special)[:20]:
    print(s)