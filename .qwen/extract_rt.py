import base64, re, subprocess, json, time, urllib.request
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def enc(key, block):
    e = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return e.update(block) + e.finalize()
def xor(a, b): return bytes(x ^ y for x, y in zip(a, b))
def cmac(key, data):
    L = enc(key, b'\x00'*16)
    def shl(x):
        val = (int.from_bytes(x,'big')<<1)&((1<<128)-1); out=val.to_bytes(16,'big')
        if x[0]&0x80: out=xor(out,b'\x00'*15+b'\x87')
        return out
    K1=shl(L); K2=shl(K1)
    n=max(1,(len(data)+15)//16); complete=(len(data)%16==0 and len(data)>0)
    last=data[(n-1)*16:]
    if complete: last=xor(last,K1)
    else: last=xor(last+b'\x80'+b'\x00'*(16-len(last)-1),K2)
    x=b'\x00'*16
    for i in range(n-1): x=enc(key,xor(data[i*16:(i+1)*16],x))
    return enc(key,xor(last,x))
def dbl(b):
    n=int.from_bytes(b,'big'); msb=n>>127; n=(n<<1)&((1<<128)-1)
    return (n^0x87 if msb else n).to_bytes(16,'big')
def s2v(k1,ad,pt):
    d=xor(dbl(cmac(k1,b'\x00'*16)),cmac(k1,ad))
    t = pt[:-16]+xor(pt[-16:],d) if len(pt)>=16 else xor(dbl(d),pt+b'\x80'+b'\x00'*(15-len(pt)))
    return cmac(k1,t)
def siv_decrypt(key64,blob,ad):
    k1,k2=key64[:32],key64[32:]; v,ct=blob[:16],blob[16:]
    q=bytearray(v); q[8]&=0x7f; q[12]&=0x7f
    dec=Cipher(algorithms.AES(k2),modes.CTR(bytes(q))).decryptor()
    return dec.update(ct)+dec.finalize()

xml = subprocess.run(['adb','shell','su','-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True,text=True).stdout
def keyset_hex(tag): return re.search(tag+r'">([0-9a-f]+)<',xml).group(1)
vks=bytes.fromhex(keyset_hex('value_keyset__')); kks=bytes.fromhex(keyset_hex('key_keyset__'))
vkey=vks[vks.find(bytes.fromhex('1a20'))+2:][:32]
kkey=kks[kks.find(bytes.fromhex('1240'))+2:][:64]
AD=b'org.xbet.client1SECURE_SHARED_PREFERENCES'
vals=re.findall(r'<string name="([^"]+)">([^<]+)</string>',xml)
vals=[(n,v) for n,v in vals if not n.startswith('__')]
vg=AESGCM(vkey); now=time.time()
jwt_re=re.compile(rb'eyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+')
store={}
for name_b64,val_b64 in vals:
    kname=siv_decrypt(kkey,base64.b64decode(name_b64)[5:],AD)
    try: kname_s=kname.decode('utf-8','replace')
    except: kname_s=repr(kname)
    vblob=base64.b64decode(val_b64)[5:]
    vout=None
    for aad in (name_b64.encode(),kname,b''):
        try: vout=vg.decrypt(vblob[:12],vblob[12:],aad); break
        except: continue
    if vout is None: continue
    m=jwt_re.search(vout)
    if m:
        tok=m.group().decode()
        try:
            p=tok.split('.')[1]; p+='='*(-len(p)%4)
            exp=json.loads(base64.urlsafe_b64decode(p)).get('exp')
        except: exp=None
        store[kname_s]=(tok,exp)
        iso=time.strftime('%Y-%m-%d %H:%M',time.gmtime(exp)) if exp else '?'
        print(f"{kname_s}: exp={exp} ({iso}) {'FUTURE' if exp and exp>now else 'EXPIRED'}")

URL='https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
# order: refresh_token first, then new_user_token
cands=[]
for k in ('refresh_token','new_user_token'):
    if k in store: cands.append((k,)+store[k])
print("\n=== POST probing", len(cands), "candidates ===")
saved=False
for k,tok,exp in cands:
    body=json.dumps({'RefreshToken':tok,'Language':'uz_UZ'}).encode()
    req=urllib.request.Request(URL,data=body,headers={'Content-Type':'application/json','User-Agent':'okhttp/4.12.0'})
    try:
        raw=urllib.request.urlopen(req,timeout=25).read().decode()
    except Exception as ex:
        print(f"{k}: ERR {ex}"); continue
    j=json.loads(raw)
    print(f"{k}: {raw[:200]}")
    v=j.get('Value') or {}
    if j.get('Success') and v.get('RefreshToken'):
        rt=v['RefreshToken']; at=v.get('Token')
        open(r'D:\Crash Bot\crash_bot\.qwen\refresh_token.txt','w',encoding='utf-8').write(rt)
        try: sess=json.load(open(r'D:\Crash Bot\crash_bot\.qwen\direct_session.json',encoding='utf-8'))
        except: sess={}
        sess['refresh_token']=rt
        if at: sess['access_token']=at
        json.dump(sess,open(r'D:\Crash Bot\crash_bot\.qwen\direct_session.json','w',encoding='utf-8'),indent=2)
        p=rt.split('.')[1]; p+='='*(-len(p)%4)
        re_=json.loads(base64.urlsafe_b64decode(p)).get('exp')
        print(f"[+] SAVED rotated RT, exp {time.strftime('%Y-%m-%d %H:%M',time.gmtime(re_))}")
        saved=True; break
print("RESULT:", "SAVED" if saved else "NONE WORKED")
