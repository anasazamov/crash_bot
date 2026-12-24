import socket, ssl, threading, datetime, tempfile, os
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

CONFIG = r"C:\Users\UltraPC\AppData\Local\httptoolkit\Config"
ca_cert = x509.load_pem_x509_certificate(open(CONFIG + r"\ca.pem", "rb").read())
ca_key = serialization.load_pem_private_key(open(CONFIG + r"\ca.key", "rb").read(), password=None)

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
now = datetime.datetime.now(datetime.timezone.utc)
leaf = (x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test.local")]))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("test.local")]), False)
        .sign(ca_key, hashes.SHA256()))

cf = tempfile.NamedTemporaryFile(delete=False, suffix=".pem"); cf.write(leaf.public_bytes(serialization.Encoding.PEM) + open(CONFIG + r"\ca.pem","rb").read()); cf.close()
kf = tempfile.NamedTemporaryFile(delete=False, suffix=".key"); kf.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())); kf.close()

sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); sctx.load_cert_chain(cf.name, kf.name)
cctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); cctx.load_verify_locations(CONFIG + r"\ca.pem"); cctx.check_hostname = True

def server():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", 8443)); s.listen(1)
    conn, _ = s.accept()
    tls = sctx.wrap_socket(conn, server_side=True)
    tls.sendall(b"hello")
    tls.close(); s.close()

threading.Thread(target=server, daemon=True).start()
import time; time.sleep(0.5)
try:
    c = socket.create_connection(("127.0.0.1", 8443), timeout=5)
    t = cctx.wrap_socket(c, server_hostname="test.local")
    print("CLIENT OK:", t.recv(10))
except Exception as e:
    print("CLIENT FAIL:", type(e).__name__, e)