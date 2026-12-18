"""Capture the ClientHello that Python's ssl module emits (which WORKS against
these Cloudflare IPs) via MemoryBIO, send it raw, and diff its extension list
against the hand-built one. Settles whether decode_error is a CH-content issue
or a transport issue."""
import socket
import ssl
import struct

IP = "104.18.41.64"
SNI = "gamscdn.com"


def capture_python_ch() -> bytes:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_alpn_protocols(["h2", "http/1.1"])
    bio_in = ssl.MemoryBIO()
    bio_out = ssl.MemoryBIO()
    sslobj = ctx.wrap_bio(bio_in, bio_out, server_hostname=SNI)
    try:
        sslobj.do_handshake()
    except ssl.SSLWantReadError:
        pass
    except ssl.SSLError as exc:
        print(f"  (do_handshake note: {exc})")
    return bio_out.read()


def parse_extensions(blob: bytes, label: str) -> None:
    """blob is a full TLS record(s); find the ClientHello and list extensions."""
    # Find handshake record type 1 (ClientHello)
    i = 0
    while i + 5 <= len(blob):
        rtype = blob[i]
        rlen = struct.unpack(">H", blob[i+3:i+5])[0]
        rec = blob[i+5:i+5+rlen]
        if rtype == 22 and len(rec) >= 4 and rec[0] == 1:
            body = rec[4:]
            # legacy_version(2) random(32) sid(1+len)
            j = 2 + 32
            sid_len = body[j]
            j += 1 + sid_len
            cs_len = struct.unpack(">H", body[j:j+2])[0]
            j += 2 + cs_len
            comp_len = body[j]
            j += 1 + comp_len
            ext_total = struct.unpack(">H", body[j:j+2])[0]
            j += 2
            end = j + ext_total
            names = {0:"server_name",10:"supported_groups",11:"ec_point_formats",13:"sig_algs",
                     16:"alpn",21:"padding",23:"extension_attributes",27:"compress_certificate",
                     28:"record_size_limit",41:"psk_key_exchange_modes",43:"supported_versions",
                     45:"pre_shared_key",51:"key_share",57:"grease",65037:"ECH",
                     44:"cookie",42:"early_data",46:"server_certificate",47:"certificate_authorities",
                     48:"oid_filters",49:"post_handshake_auth",50:"signature_algorithms_cert"}
            print(f"  [{label}] {ext_total} bytes of extensions:")
            while j + 4 <= end:
                eid, elen = struct.unpack(">HH", body[j:j+4])
                print(f"     {names.get(eid, hex(eid))} (id={eid}) len={elen}")
                j += 4 + elen
            return
        i += 5 + rlen
    print(f"  [{label}] no ClientHello handshake record found in {len(blob)} bytes")


def send_raw(ch: bytes, label: str) -> None:
    print(f"\n=== raw-send {label}: {len(ch)} bytes to {IP} SNI={SNI} ===")
    try:
        s = socket.create_connection((IP, 443), timeout=10)
    except OSError as exc:
        print(f"  CONNECT-FAIL: {exc!r}")
        return
    try:
        s.sendall(ch)
        s.settimeout(10)
        try:
            data = s.recv(65536)
        except ConnectionResetError:
            print("  RESULT: RST")
            return
        except socket.timeout:
            print("  RESULT: timeout")
            return
        if not data:
            print("  RESULT: EOF")
            return
        rtype = data[0]
        if rtype == 21 and len(data) >= 7:
            print(f"  RESULT: ALERT level={data[5]} desc={data[6]}")
        elif rtype == 22 and len(data) > 5:
            print(f"  RESULT: handshake type={data[5]} (2=ServerHello) -> SUCCESS")
        else:
            print(f"  RESULT: {len(data)}b type={rtype}")
    finally:
        try: s.close()
        except OSError: pass


py_ch = capture_python_ch()
print(f"Python ssl ClientHello captured: {len(py_ch)} bytes")
print(f"  head: {py_ch[:5].hex()}  (record type={py_ch[0]})")
parse_extensions(py_ch, "python-ssl")
send_raw(py_ch, "python-ssl CH")

# Also: does a normal wrapped ssl connection to this IP+SNI work end-to-end?
print("\n=== control: wrapped ssl connection ===")
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
try:
    raw = socket.create_connection((IP, 443), timeout=10)
    tls = ctx.wrap_socket(raw, server_hostname=SNI)
    print(f"  wrapped handshake OK, cipher={tls.cipher()[0]}, version={tls.version()}")
    tls.close()
except OSError as exc:
    print(f"  wrapped FAIL: {exc!r}")