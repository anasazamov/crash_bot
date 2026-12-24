from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

def enc(key, block):
    e = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return e.update(block) + e.finalize()

def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))

def cmac(key, data):
    L = enc(key, b'\x00'*16)
    def shl(x):
        out = x[1:] + b'\x00'
        if x[0] & 0x80:
            out = xor(out, b'\x00'*15 + b'\x87')
        return out
    K1 = shl(L)
    K2 = shl(K1)
    n = max(1, (len(data) + 15) // 16)
    complete = (len(data) % 16 == 0 and len(data) > 0)
    last = data[(n-1)*16:]
    if complete:
        last = xor(last, K1)
    else:
        last = last + b'\x80' + b'\x00'*(16-len(last)-1)
        last = xor(last, K2)
    x = b'\x00'*16
    for i in range(n-1):
        x = enc(key, xor(data[i*16:(i+1)*16], x))
    return enc(key, xor(last, x))

# RFC 4493 test vectors
key = bytes.fromhex('2b7e151628aed2a6abf7158809cf4f3c')
m0 = bytes.fromhex('6bc1bee22e409f96e93d7e117393172a')
exp0 = '070a16b46b4d4144f79bdd9dd04a287c'
m1 = bytes.fromhex('6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51')
exp1 = 'dfa66747de9ae63030ca32611497c827'
print('vec0', cmac(key, m0).hex(), 'OK' if cmac(key, m0).hex()==exp0 else 'FAIL')
print('vec1', cmac(key, m1).hex(), 'OK' if cmac(key, m1).hex()==exp1 else 'FAIL')