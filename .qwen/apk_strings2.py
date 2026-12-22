import zipfile, re, collections

z = zipfile.ZipFile(r'D:\Crash Bot\crash_bot\.qwen\app.apk')
hosts = collections.Counter()
ips = collections.Counter()
special = set()
total = 0
for info in z.infolist():
    if info.file_size > 80 * 1024 * 1024:
        continue
    try:
        data = z.read(info)
    except Exception:
        continue
    total += len(data)
    for pat in (rb'https?://([a-zA-Z0-9.\-]+)', rb'wss?://([a-zA-Z0-9.\-]+)'):
        for m in re.finditer(pat, data):
            h = m.group(1).decode('ascii', 'ignore').lower().rstrip('.')
            if h and not h.startswith(('www.w3.org', 'ns.adobe.com', 'purl.org', 'schemas', 'xml')):
                hosts[h] += 1
    for m in re.finditer(rb'\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b', data):
        s = m.group(1)
        p = s.split(b'.')
        if all(0 <= int(x) <= 255 for x in p):
            ips[s.decode()] += 1
    for m in re.finditer(rb'[ -~]{6,110}', data):
        s = m.group().decode()
        ls = s.lower()
        if ('dns-query' in ls) or ('quic' in ls) or ('doh' in ls) or re.search(r'\bh3\b|\bh3-|,h3|h3,', ls):
            special.add(s.strip()[:100])

print('entries scanned, total MB:', total // 1048576)
print('--- hosts by frequency (top 40) ---')
for h, c in hosts.most_common(40):
    print(f'{c:5d}  {h}')
print('--- IPv4 literals (top 20) ---')
for ip, c in ips.most_common(20):
    print(f'{c:5d}  {ip}')
print('94.241.188.54 occurrences:', ips.get('94.241.188.54', 0), '| any 94.241.x:', [i for i in ips if i.startswith('94.241')][:5])
print('--- doh/dns/quic/h3 strings (cap 25) ---')
for s in sorted(special)[:25]:
    print(s)