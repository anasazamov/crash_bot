"""Minimal MITM capture proxy reusing HTTP Toolkit's root CA.
Listens on 127.0.0.1:8001. Logs request/response bodies to .qwen/mitm_log.jsonl
"""
import socket, ssl, threading, json, os, datetime, sys, tempfile
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

CONFIG = r"C:\Users\UltraPC\AppData\Local\httptoolkit\Config"
LOG = r"D:\Crash Bot\crash_bot\.qwen\mitm_log.jsonl"
PORT = 8002

ca_cert = x509.load_pem_x509_certificate(open(os.path.join(CONFIG, "ca.pem"), "rb").read())
ca_key = serialization.load_pem_private_key(open(os.path.join(CONFIG, "ca.key"), "rb").read(), password=None)

_cert_cache = {}
_lock = threading.Lock()

def server_ctx(host):
    with _lock:
        if host in _cert_cache:
            return _cert_cache[host]
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, host)]))
                .issuer_name(ca_cert.subject)
                .public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(days=1))
                .not_valid_after(now + datetime.timedelta(days=365))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), False)
                .sign(ca_key, hashes.SHA256()))
        cert_pem = cert.public_bytes(serialization.Encoding.PEM)
        key_pem = key.private_bytes(serialization.Encoding.PEM,
                                    serialization.PrivateFormat.TraditionalOpenSSL,
                                    serialization.NoEncryption())
        ca_pem = open(os.path.join(CONFIG, "ca.pem"), "rb").read()
        cf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
        cf.write(cert_pem + ca_pem)  # send leaf + CA chain
        cf.close()
        kf = tempfile.NamedTemporaryFile(delete=False, suffix=".key"); kf.write(key_pem); kf.close()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cf.name, kf.name)
        _cert_cache[host] = ctx
        return ctx

upstream_ctx = ssl.create_default_context()
upstream_ctx.check_hostname = False
upstream_ctx.verify_mode = ssl.CERT_NONE

log_lock = threading.Lock()
def log(obj):
    obj["t"] = datetime.datetime.now().isoformat()
    with log_lock:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def read_headers(f):
    lines = []
    while True:
        line = f.readline()
        if not line:
            return None, None
        if line in (b"\r\n", b"\n"):
            break
        lines.append(line)
    if not lines:
        return None, None
    req_line = lines[0].decode("latin1").strip()
    headers = {}
    for l in lines[1:]:
        s = l.decode("latin1")
        if ":" in s:
            k, v = s.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return req_line, headers

def read_body(f, headers):
    if headers.get("transfer-encoding", "").lower() == "chunked":
        data = b""
        while True:
            size_line = f.readline().strip()
            if not size_line:
                break
            size = int(size_line.split(b";")[0], 16)
            if size == 0:
                f.readline()
                break
            data += f.read(size)
            f.readline()
        return data
    cl = headers.get("content-length")
    if cl:
        return f.read(int(cl))
    return b""

def recv_headers(conn):
    """Read request head byte-by-byte (NO read-ahead) so a TLS ClientHello
    arriving right after the CONNECT line stays in the kernel buffer."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        b_ = conn.recv(1)
        if not b_:
            return None, None
        buf += b_
    head, _, _ = buf.partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    req_line = lines[0].decode("latin1").strip()
    headers = {}
    for l in lines[1:]:
        s = l.decode("latin1")
        if ":" in s:
            k, v = s.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return req_line, headers

def read_body_conn(conn, headers):
    if headers.get("transfer-encoding", "").lower() == "chunked":
        chunks = b""
        buf = b""
        while True:
            while b"\r\n" not in buf:
                c = conn.recv(1)
                if not c:
                    return chunks
                buf += c
            size_line, _, buf = buf.partition(b"\r\n")
            size = int(size_line.split(b";")[0], 16)
            if size == 0:
                break
            while len(buf) < size + 2:
                c = conn.recv(4096)
                if not c:
                    break
                buf += c
            chunks += buf[:size]
            buf = buf[size + 2:]
        return chunks
    cl = headers.get("content-length")
    if cl:
        data = b""
        n = int(cl)
        while len(data) < n:
            chunk = conn.recv(4096)
            if not chunk:
                break
            data += chunk
        return data
    return b""

def handle(conn, addr):
    host = None
    try:
        conn.settimeout(60)
        req_line, headers = recv_headers(conn)
        if not req_line:
            return
        parts = req_line.split(" ", 2)
        method, target = parts[0], parts[1] if len(parts) > 1 else None
        if method == "CONNECT":
            host = target.split(":")[0]
            conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            tls = server_ctx(host).wrap_socket(conn, server_side=True)
            tf = tls.makefile("rb")
            while True:
                rl, hh = read_headers(tf)
                if not rl:
                    break
                m, p, _ = rl.split(" ", 2)
                body = read_body(tf, hh)
                up = socket.create_connection((host, 443), timeout=30)
                uts = upstream_ctx.wrap_socket(up, server_hostname=host)
                uf = uts.makefile("rb")
                req_head = f"{m} {p} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in hh.items() if k not in ("proxy-connection",)) + f"Content-Length: {len(body)}\r\n\r\n"
                uts.sendall(req_head.encode("latin1") + body)
                rline = uf.readline()
                if not rline:
                    break
                rheaders = {}
                while True:
                    l = uf.readline()
                    if l in (b"\r\n", b"\n", b""):
                        break
                    s = l.decode("latin1")
                    if ":" in s:
                        k, v = s.split(":", 1)
                        rheaders[k.strip().lower()] = v.strip()
                rbody = read_body(uf, rheaders)
                status = rline.decode("latin1").strip()
                log({"host": host, "method": m, "path": p,
                     "req": body.decode("utf-8", "replace")[:2000],
                     "status": status,
                     "resp": rbody.decode("utf-8", "replace")[:4000]})
                resp_head = status.encode() + b"\r\n" + b"".join(f"{k}: {v}\r\n".encode() for k, v in rheaders.items()) + b"\r\n"
                tls.sendall(resp_head + rbody)
                uts.close()
                if hh.get("connection", "").lower() == "close":
                    break
            tls.close()
        else:
            # plain HTTP proxying
            from urllib.parse import urlsplit
            u = urlsplit(target)
            host = u.hostname
            port = u.port or 80
            body = read_body_conn(conn, headers)
            up = socket.create_connection((host, port), timeout=30)
            uf = up.makefile("rb")
            path = u.path or "/"
            if u.query:
                path += "?" + u.query
            req_head = f"{method} {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + f"\r\n"
            up.sendall(req_head.encode("latin1") + body)
            rline = uf.readline()
            rheaders = {}
            while True:
                l = uf.readline()
                if l in (b"\r\n", b"\n", b""):
                    break
                s = l.decode("latin1")
                if ":" in s:
                    k, v = s.split(":", 1)
                    rheaders[k.strip().lower()] = v.strip()
            rbody = read_body(uf, rheaders)
            log({"host": host, "method": method, "path": path,
                 "req": body.decode("utf-8", "replace")[:2000],
                 "status": rline.decode("latin1").strip(),
                 "resp": rbody.decode("utf-8", "replace")[:4000]})
            conn.sendall(rline + b"".join(f"{k}: {v}\r\n".encode() for k, v in rheaders.items()) + b"\r\n" + rbody)
            up.close()
    except Exception as e:
        log({"error": str(e), "addr": str(addr), "host": host})
    finally:
        try:
            conn.close()
        except Exception:
            pass

def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PORT))
    s.listen(50)
    print(f"MITM proxy listening on {PORT}", flush=True)
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handle, args=(conn, addr), daemon=True).start()

if __name__ == "__main__":
    main()