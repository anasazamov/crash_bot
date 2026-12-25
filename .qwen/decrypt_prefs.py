import base64, xml.etree.ElementTree as ET, json, urllib.request, os, subprocess, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# M2 fix: always pull fresh from device via root shell instead of using stale cache
XML=os.path.expandvars(r'%TEMP%\secure_prefs.xml')
BASE=r'D:\Crash Bot\crash_bot\.qwen'
DEVICE_PATH='/data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'

print('[decrypt_prefs] Pulling fresh prefs from device (root)...', flush=True)
result = subprocess.run(
    ['adb', 'shell', 'su', '-c', f'cat {DEVICE_PATH}'],
    capture_output=True, text=True, timeout=30
)
if result.returncode != 0 or not result.stdout.strip():
    print(f'FATAL: adb shell su failed: rc={result.returncode} stderr={result.stderr}', file=sys.stderr)
    raise SystemExit(1)
# Write to temp file for XML parsing
with open(XML, 'w', encoding='utf-8') as f:
    f.write(result.stdout)
print(f'[decrypt_prefs] Got {len(result.stdout)} bytes from device', flush=True)
def parse_fields(b):
    out={}; i=0
    while i<len(b):
        tag=b[i]; i+=1; fn=tag>>3; wt=tag&7
        if wt==0:
            v=0;s=0
            while b[i]&0x80: v|=(b[i]&0x7f)<<s;s+=7;i+=1
            v|=b[i]<<s;i+=1; out[fn]=('v',v)
        elif wt==2:
            n=0;s=0
            while b[i]&0x80: n|=(b[i]&0x7f)<<s;s+=7;i+=1
            n|=b[i]<<s;i+=1; out[fn]=('b',b[i:i+n]); i+=n
        elif wt==5: out[fn]=('b',b[i:i+4]); i+=4
        elif wt==1: out[fn]=('b',b[i:i+8]); i+=8
    return out
def aes_key(hex_keyset):
    ks=parse_fields(bytes.fromhex(hex_keyset))
    key=parse_fields(ks[2][1]); kd=parse_fields(key[1][1]); gcm=parse_fields(kd[2][1])
    return gcm[3][1]
tree=ET.parse(XML); root=tree.getroot()
keyset_hex=None; entries=[]
for s in root.iter('string'):
    name=s.get('name'); val=(s.text or '').strip()
    if name.endswith('value_keyset__'): keyset_hex=val
    elif not name.endswith('key_keyset__'): entries.append((name,val))
if not keyset_hex:
    print('FATAL: no value_keyset found'); raise SystemExit(1)
key=aes_key(keyset_hex)
print('AES key len',len(key))
def dec(name_b64,val_b64,aad_mode,prefix):
    raw=base64.b64decode(val_b64)[prefix:]
    nonce=raw[:12]; ct=raw[12:]
    aad=name_b64.encode() if aad_mode=='name' else (b'' if aad_mode=='empty' else None)
    return AESGCM(key).decrypt(nonce,ct,aad)[8:]
best=None
for aad_mode in ['name','empty','none']:
    for prefix in [5,0,1,4,9]:
        jwts=[]; errs=0
        for name,val in entries:
            try:
                s=dec(name,val,aad_mode,prefix).decode('utf-8')
                if s.startswith('eyJ'): jwts.append(s)
            except Exception: errs+=1
        print(f'combo aad={aad_mode} prefix={prefix}: {len(jwts)} JWTs, {errs} errs')
        if jwts and (best is None or len(jwts)>len(best[2])): best=(aad_mode,prefix,jwts)
if best is None:
    print('NO combination produced a JWT'); raise SystemExit(1)
aad_mode,prefix,jwts=best
print('BEST combo:',aad_mode,'prefix',prefix)
for s in jwts: print('JWT len',len(s),'head',s[:30])
url='https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
for s in jwts:
    body=json.dumps({'RefreshToken':s,'Language':'uz_UZ'}).encode()
    req=urllib.request.Request(url,data=body,headers={'Content-Type':'application/json'})
    try: resp=json.loads(urllib.request.urlopen(req,timeout=15).read())
    except Exception as e: print('err',s[:20],e); continue
    if resp.get('Success'):
        v=resp['Value']
        print('SUCCESS! RT head',s[:20],'len',len(s),'-> new RT len',len(v['RefreshToken']),'AT len',len(v['Token']))
        open(os.path.join(BASE,'refresh_token.txt'),'w').write(v['RefreshToken'])
        open(os.path.join(BASE,'access_token.txt'),'w').write(v['Token'])
        print('WROTE refresh_token.txt + access_token.txt')
        break
    else: print('not RT:',s[:20],resp.get('Error'),resp.get('ErrorCode'))