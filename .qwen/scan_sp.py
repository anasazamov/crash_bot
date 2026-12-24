import os,glob,base64,xml.etree.ElementTree as ET
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
def parse_fields(b):
    out={};i=0
    while i<len(b):
        tag=b[i];i+=1;fn=tag>>3;wt=tag&7
        if wt==0:
            v=0;s=0
            while i<len(b) and b[i]&0x80:v|=(b[i]&0x7f)<<s;s+=7;i+=1
            if i<len(b):v|=b[i]<<s;i+=1
            out[fn]=('v',v)
        elif wt==2:
            n=0;s=0
            while i<len(b) and b[i]&0x80:n|=(b[i]&0x7f)<<s;s+=7;i+=1
            if i<len(b):n|=b[i]<<s;i+=1
            out[fn]=('b',b[i:i+n]);i+=n
        elif wt==5:out[fn]=('b',b[i:i+4]);i+=4
        elif wt==1:out[fn]=('b',b[i:i+8]);i+=8
        else:break
    return out
def candidate_keys(hex_keyset):
    try:ks=parse_fields(bytes.fromhex(hex_keyset))
    except Exception:return []
    keys=[]
    def walk(o,d=0):
        if d>7:return
        for fn,(t,v) in o.items():
            if t=='b':
                if len(v)==32:keys.append(v)
                try:walk(parse_fields(v),d+1)
                except Exception:pass
    walk(ks)
    return keys
d=os.path.expandvars(r'%TEMP%\sp')
files=glob.glob(os.path.join(d,'*'))
allkeys=[]
entries=[]  # (file, name, b64val)
for f in files:
    if not f.endswith('.xml'):continue
    try:root=ET.parse(f).getroot()
    except Exception as e:print('parse fail',os.path.basename(f),e);continue
    for s in root.iter('string'):
        name=s.get('name');val=(s.text or '').strip()
        if 'keyset' in name.lower():
            ks=candidate_keys(val)
            print(f'KEYSET in {os.path.basename(f)} name={name} -> {len(ks)} candidate 32B keys')
            allkeys+=ks
        else:
            entries.append((os.path.basename(f),name,val))
# dedupe keys
uniq=[]
for k in allkeys:
    if k not in uniq:uniq.append(k)
print('total candidate keys:',len(uniq))
def dec(key,val,aad,prefix):
    raw=base64.b64decode(val)[prefix:]
    return AESGCM(key).decrypt(raw[:12],raw[12:],aad)
found=0
for fn,name,val in entries:
    if not val:continue
    for ki,key in enumerate(uniq):
        for prefix in (5,):
            for aad in (name.encode(),b''):
                try:pt=dec(key,val,aad,prefix)
                except Exception:continue
                # strip 8-byte header, check printable
                body=pt[8:] if len(pt)>8 else pt
                try:s=body.decode('utf-8')
                except Exception:continue
                if all(32<=ord(c)<127 or c in '\n\t' for c in s) and len(s)>0:
                    isjwt=s.startswith('eyJ')
                    print(f'DEC file={fn} name={name} key#{ki} aad={"name" if aad else "empty"} jwt={isjwt} len={len(s)}')
                    print('   ',s[:80].replace(chr(10),' '))
                    found+=1
                    break
            else:continue
            break
        else:continue
        break
print('total decoded printable entries:',found)