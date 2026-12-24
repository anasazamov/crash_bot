import subprocess, hashlib, datetime
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CONFIG = r"C:\Users\UltraPC\AppData\Local\httptoolkit\Config"
ca_cert = x509.load_pem_x509_certificate(open(CONFIG + r"\ca.pem", "rb").read())
ca_key = serialization.load_pem_private_key(open(CONFIG + r"\ca.key", "rb").read(), password=None)

print("CA subject:", ca_cert.subject)
print("CA issuer:", ca_cert.issuer)
print("CA valid:", ca_cert.not_valid_before_utc, "->", ca_cert.not_valid_after_utc)
print("key match:", ca_key.public_key().public_numbers() == ca_cert.public_key().public_numbers())
print("CA basicConstraints:", ca_cert.extensions.get_extension_for_class(x509.BasicConstraints).value)

# subject hash old (for Android cacerts naming)
def hash_old(cert):
    # DER of subject, MD5, little-endian 32-bit
    der = cert.subject.public_bytes()
    md5 = hashlib.md5(der).digest()
    return int.from_bytes(md5[:4], "little")

h = hash_old(ca_cert)
print("subject_hash_old:", h)

out = subprocess.run(["adb", "shell", f"ls /system/etc/security/cacerts/ | grep -i '{h}'"],
                     capture_output=True, text=True, timeout=20)
print("phone cacerts match:", repr(out.stdout), repr(out.stderr))
out2 = subprocess.run(["adb", "shell", "ls /system/etc/security/cacerts/ | wc -l"],
                      capture_output=True, text=True, timeout=20)
print("phone cacerts count:", out2.stdout.strip())
out3 = subprocess.run(["adb", "shell", "su -c 'grep -l -i -r httptoolkit /system/etc/security/cacerts/ 2>/dev/null | head -3'"],
                      capture_output=True, text=True, timeout=20)
print("httptoolkit-named certs:", repr(out3.stdout))