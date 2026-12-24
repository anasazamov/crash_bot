import frida, time, zlib, re, os, sys, base64
BASE=r'D:\Crash Bot\crash_bot\.qwen'
out=open(os.path.join(BASE,'ssl_gzip_out.txt'),'w',encoding='utf-8',errors='replace')
def log(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); out.write(s+'\n'); out.flush()
pat=re.compile(rb'eyJ[A-Za-z0-9_\-]{20,}')
seen=set()
def inflate_all(data):
    res=[]
    i=0
    while True:
        i=data.find(b'\x1f\x8b\x08',i)
        if i<0: break
        for wbits in (zlib.MAX_WBITS|16, -zlib.MAX_WBITS, zlib.MAX_WBITS):
            try:
                d=zlib.decompressobj(wbits); r=d.decompress(data[i:])
                if r: res.append(r); break
            except Exception: pass
        i+=3
    return res
def scan(data,tag):
    for h in sorted(set(x[:40] for x in pat.findall(data))):
        key=(tag,h)
        if key in seen: continue
        seen.add(key); log(tag,'JWT head:',h.decode())
    if b'RefreshToken' in data: log(tag,'>> contains RefreshToken; first200:',data[:200])
    if b'"Token"' in data or b'"token"' in data: log(tag,'>> contains Token field')
    if b'Success' in data and (b'true' in data): log(tag,'>> Success field present')
def on_message(msg,data):
    if msg['type']=='send':
        p=msg['payload']
        if 'err' in p: log('ERR',p['err']); return
        if p.get('ready'): log('hook ready'); return
        if p.get('hooked'): log('hooked',p['hooked']); return
        d=base64.b64decode(p['b64'])
        tag=f"[{p['dir']} len={p['len']} gz={p['gzip']}]"
        scan(d,tag+' RAW')
        for r in inflate_all(d): scan(r,tag+' INF')
    elif msg['type']=='error':
        log('JSERR',msg.get('description'))
device=frida.get_usb_device()
try:
    pid=device.spawn(['org.xbet.client1']); mode='spawn'
except Exception as e:
    log('spawn failed',e); pid=None; mode='attach'
if pid is not None:
    session=device.attach(pid)
else:
    pid=device.get_process('org.xbet.client1').pid; session=device.attach(pid)
script=session.create_script(open(os.path.join(BASE,'ssl_gzip.js')).read())
script.on('message',on_message)
script.load()
if pid is not None and mode=='spawn': device.resume(pid)
log('capturing from pid',pid,'mode',mode,'for 100s...')
time.sleep(100)
log('DONE. distinct JWT heads seen:',len(seen))
out.close()