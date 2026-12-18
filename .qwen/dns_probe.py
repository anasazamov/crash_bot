"""Quick DNS resolution check for the ECH bypass investigation."""
import socket

socket.setdefaulttimeout(8)
for h in ["1xbet.com", "www.1xbet.com", "mm.1xbet.com", "gamscdn.com",
          "cloudflare-ech.com", "google.com", "one.one.one.one"]:
    try:
        print(h, "->", socket.gethostbyname(h))
    except Exception as e:
        print(h, "FAIL", repr(e))