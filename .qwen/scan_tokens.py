import os, glob, re
roots=[os.path.expandvars(r'%TEMP%\dbpull')]
# also scan shared_prefs XMLs pulled earlier
sp=os.path.expandvars(r'%TEMP%\secure_prefs.xml')
targets=[]
for r in roots:
    targets+=glob.glob(os.path.join(r,'**','*'),recursive=True)
if os.path.exists(sp): targets.append(sp)
# also pull-scan the unsecure prefs if present locally
un=os.path.expandvars(r'%TEMP%\unsecure_prefs.xml')
if os.path.exists(un): targets.append(un)
pat=re.compile(rb'eyJ[A-Za-z0-9_\-]{20,}')
for t in targets:
    if not os.path.isfile(t): continue
    try: data=open(t,'rb').read()
    except Exception as e: print('skip',t,e); continue
    hits=pat.findall(data)
    uniq=set(h[:40] for h in hits)
    if hits:
        print(f'{os.path.basename(t)}: {len(hits)} JWT-ish hits, {len(uniq)} distinct heads')
        for h in list(uniq)[:8]: print('   head:',h.decode('ascii','replace'))
    else:
        print(f'{os.path.basename(t)}: 0 hits')