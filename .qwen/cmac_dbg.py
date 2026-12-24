from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

def enc(key, block):
    e = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return e.update(block) + e.finalize()

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

key = bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c')
L = enc(key, b'\x00'*16)
print('L =', L.hex())

def shl(x):
    val = (int.from_bytes(x, 'big') << 1) & ((1 << 128) - 1)
    out = val.to_bytes(16, 'big')
    if x[0] & 0x80:
        out = xor(out, b'\x00'*15 + b'\x87')
    return out

K1 = shl(L)
K2 = shl(K1)
print('K1 =', K1.hex())
print('K2 =', K2.hex())

# RFC 4493 expected: K1 = 00000000000000000000000000000000? No.
# Expected from RFC: L=7df76b0c6a8d73be78013cff5824e1d6 (for this key? let me check)
# Actually RFC 4493 uses AES-128 with key 2b7e151628aed2a6abf7158809cf4f3c
# and the first test vector message is 16 bytes.
m0 = bytes.fromhex('6bc1bee22e409f96e93d7e117393172a')
# complete block -> XOR with K1
last = xor(m0, K1)
print('last =', last.hex())
result = enc(key, last)
print('CMAC =', result.hex())
print('expected = 070a16b46b4d4144f79bdd9dd04a287c')