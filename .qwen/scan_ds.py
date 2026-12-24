import os, glob, re
d=os.path.expandvars(r'%TEMP%\dspull')
pat=re.compile(rb'eyJ[A-Za-z0-9_\-]{20,}')
files=glob.glob(os.path.join(d,'**','*'),recursive=True)
print('files found:',len(files))
for t in files:
    if not os.path.isfile(t): continue
    data=open(t,'rb').read()
    hits=pat.findall(data)
    uniq=sorted(set(h[:40] for h in hits))
    print(f'--- {os.path.basename(t)} ({len(data)} bytes): {len(hits)} JWT hits, {len(uniq)} distinct')
    for h in uniq[:10]: print('    head:',h.decode('ascii','replace'))
    # also look for the word Token / RefreshToken / Access as plaintext keys
    for kw in [b'RefreshToken',b'AccessToken',b'Token',b'refresh',b'access']:
        c=data.count(kw)
        if c: print(f'    kw {kw.decode()}: {c}')