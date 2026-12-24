import datetime
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtensionOID

CONFIG = r"C:\Users\UltraPC\AppData\Local\httptoolkit\Config"
ca_cert = x509.load_pem_x509_certificate(open(CONFIG + r"\ca.pem", "rb").read())
ca_key = serialization.load_pem_private_key(open(CONFIG + r"\ca.key", "rb").read(), password=None)

print("=== CA extensions ===")
for ext in ca_cert.extensions:
    print(" ", ext.oid._name, "=", ext.value, "critical:", ext.critical)

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
now = datetime.datetime.now(datetime.timezone.utc)
leaf = (x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "s2zg0bhwgyuuin.com")]))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("s2zg0bhwgyuuin.com")]), False)
        .sign(ca_key, hashes.SHA256()))

print("=== Leaf verify against CA ===")
try:
    ca_cert.public_key().verify(leaf.signature, leaf.tbs_certificate_bytes,
                                padding=__import__("cryptography.hazmat.primitives.asymmetric.padding", fromlist=["PKCS1v15"]).PKCS1v15(),
                                algorithm=hashes.SHA256())
    print("signature OK")
except Exception as e:
    print("signature FAIL:", e)

# full chain verify via openssl-style: build a store
try:
    from cryptography.hazmat.primitives.asymmetric import padding
    # verify leaf is valid for hostname
    names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
    print("leaf SAN:", names)
except Exception as e:
    print("SAN err:", e)

# Check CA signature self-consistency
try:
    ca_cert.public_key().verify(ca_cert.signature, ca_cert.tbs_certificate_bytes,
                                padding=__import__("cryptography.hazmat.primitives.asymmetric.padding", fromlist=["PKCS1v15"]).PKCS1v15(),
                                algorithm=ca_cert.signature_hash_algorithm)
    print("CA self-sig OK, hash:", ca_cert.signature_hash_algorithm.name)
except Exception as e:
    print("CA self-sig FAIL:", e)