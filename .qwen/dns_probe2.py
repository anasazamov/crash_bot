import socket
socket.setdefaulttimeout(8)
for h in ["dns.google", "cloudflare-dns.com", "1.1.1.1", "104.16.249.249",
          "dns.cloudflare.com", "cloudflare-ech.com", "1xbet.com"]:
    try:
        print(h, "->", socket.gethostbyname(h))
    except Exception as e:
        print(h, "FAIL", repr(e))