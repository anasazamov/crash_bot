import socket, concurrent.futures as cf
ips = [f'192.168.10.{i}' for i in range(1, 255)] + [f'192.168.137.{i}' for i in range(1, 255)]
def chk(ip):
    try:
        s = socket.create_connection((ip, 5555), 0.5); s.close(); return ip
    except Exception:
        return None
with cf.ThreadPoolExecutor(120) as ex:
    for r in ex.map(chk, ips):
        if r: print('OPEN', r)
print('scan done')