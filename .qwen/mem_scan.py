import frida,time,urllib.request,json,os
BASE=r'D:\Crash Bot\crash_bot\.qwen'
device=frida.get_usb_device()
pid=device.spawn(['org.xbet.client1'])
session=device.attach(pid)
src=open(os.path.join(BASE,'mem_scan.js')).read()
script=None
for attempt in range(3):
    try:
        script=session.create_script(src); break
    except Exception as e:
        print('create_script attempt',attempt,'failed:',e); time.sleep(3)
if script is None:
    print('FATAL: create_script failed'); raise SystemExit(1)
jwts=[]; done=[False]
def on_message(msg,data):
    if msg.get('type')=='send':
        p=msg['payload']
        if p.get('t')=='JWT': jwts.append(p['s'])
        elif p.get('t')=='DONE': done[0]=True
        else: print(p)
    else: print('ERR',msg)
script.on('message',on_message)
device.resume(pid)
print('spawned',pid)
script.load()
print('loaded, waiting for async scan (up to 200s)')
t0=time.time()
while not done[0] and time.time()-t0<200: time.sleep(1)
print('collected',len(jwts),'JWT candidates')
uniq=list(dict.fromkeys(jwts))
open(os.path.join(BASE,'mem_jwts.txt'),'w').write('\n'.join(uniq))
for s in uniq: print('JWT len',len(s),'head',s[:25])
url='https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken'
found_rt=False
for s in uniq:
    body=json.dumps({'RefreshToken':s,'Language':'uz_UZ'}).encode()
    req=urllib.request.Request(url,data=body,headers={'Content-Type':'application/json'})
    try:
        resp=json.loads(urllib.request.urlopen(req,timeout=15).read())
    except Exception as e:
        print('TEST err',s[:20],e); continue
    if resp.get('Success'):
        v=resp['Value']
        print('SUCCESS! candidate',s[:20],'len',len(s),'-> new RT len',len(v['RefreshToken']))
        open(os.path.join(BASE,'refresh_token.txt'),'w').write(v['RefreshToken'])
        open(os.path.join(BASE,'access_token.txt'),'w').write(v['Token'])
        print('WROTE refresh_token.txt + access_token.txt')
        found_rt=True
        break
    else:
        print('not RT:',s[:20],resp.get('Error'),resp.get('ErrorCode'))
if not found_rt: print('NO candidate was a valid RefreshToken')