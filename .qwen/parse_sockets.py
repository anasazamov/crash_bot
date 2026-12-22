import socket, struct, collections

UID = 10260  # u0_a260
raw = open(r'D:\Crash Bot\crash_bot\.qwen\sockets.txt', encoding='utf-8', errors='ignore').read().splitlines()

# dump = cat of /proc/net/tcp, tcp6, udp, udp6; each file starts with a header line
proto_idx = 0  # 1=tcp 2=tcp6 3=udp 4=udp6
eps = collections.Counter()
udp443 = False
for line in raw:
    if line.strip().startswith('sl'):
        proto_idx += 1
        continue
    f = line.split()
    if len(f) < 8:
        continue
    try:
        uid = int(f[7])
    except ValueError:
        continue
    if uid != UID:
        continue
    iphex, porthex = f[2].split(':')
    port = int(porthex, 16)
    if len(iphex) == 8:
        ip = socket.inet_ntoa(struct.pack('<I', int(iphex, 16)))
    elif len(iphex) == 32:
        b = b''.join(struct.pack('<I', int(iphex[i:i+8], 16)) for i in range(0, 32, 8))
        ip = socket.inet_ntop(socket.AF_INET6, b)
    else:
        continue
    eps[(ip, port)] += 1
    if port == 443 and proto_idx in (3, 4):
        udp443 = True

print('app uid', UID, '- unique remote endpoints:')
for (ip, port), c in eps.most_common(30):
    print(f'  {ip}:{port}  x{c}')
print('UDP entries for app with remote :443 ->', 'YES' if udp443 else 'NO')