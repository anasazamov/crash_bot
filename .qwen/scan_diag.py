import frida, json, base64, time, urllib.request

JS = r"""
function isJwtChar(c){return (c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c==='_'||c==='-'||c==='.';}
function extractAscii(addr,maxLen){let s='';for(let i=0;i<maxLen;i++){let c;try{c=String.fromCharCode(addr.add(i).readU8());}catch(e){break;}if(!isJwtChar(c))break;s+=c;}return s;}
function extractUtf16(addr,maxLen){let s='';for(let i=0;i<maxLen;i++){let u;try{u=addr.add(i*2).readU16();}catch(e){break;}if(u>127)break;let c=String.fromCharCode(u);if(!isJwtChar(c))break;s+=c;}return s;}
setTimeout(function(){
  var found={};var rawHits=0;var utf16Hits=0;var samples=[];
  var ranges=Process.enumerateRanges('rw-');
  var flutter=0;
  try{
    var m=Process.findModuleByName('libflutter.so');
    flutter=m?1:0;
  }catch(e){}
  for(var i=0;i<ranges.length;i++){
    var r=ranges[i];
    try{
      var mhit=Memory.scanSync(r.base,r.size,'65 79 4A');
      rawHits+=mhit.length;
      for(var a=0;a<mhit.length;a++){
        var s=extractAscii(mhit[a].address,700);
        if(samples.length<12)samples.push(s.slice(0,80));
        if(/^eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}$/.test(s))found[s]=1;
      }
    }catch(e){}
    try{
      var m2=Memory.scanSync(r.base,r.size,'65 00 79 00 4A 00');
      utf16Hits+=m2.length;
      for(var b=0;b<m2.length;b++){
        var s2=extractUtf16(m2[b].address,350);
        if(samples.length<12)samples.push('U:'+s2.slice(0,80));
        if(/^eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}$/.test(s2))found[s2]=1;
      }
    }catch(e){}
  }
  send({type:'diag', java:(typeof Java!=='undefined'&&Java.available), flutter:flutter, ranges:ranges.length, rawHits:rawHits, utf16Hits:utf16Hits, samples:samples, jwts:Object.keys(found)});
}, 300);
"""

dev = frida.get_usb_device(timeout=5)
pid = None
for p in dev.enumerate_processes():
    if "xbet" in p.name.lower() and "sandboxed" not in p.name.lower():
        pid = p.pid
        break
print("pid", pid)
sess = dev.attach(pid)
script = sess.create_script(JS)
res = {}
def on_message(msg, data):
    if msg.get("type") == "send":
        res.update(msg["payload"])
    elif msg.get("type") == "error":
        print("ERR", msg.get("description"))
script.on("message", on_message)
script.load()
time.sleep(30)
print("java", res.get("java"), "flutter", res.get("flutter"), "ranges", res.get("ranges"), "rawHits", res.get("rawHits"), "utf16Hits", res.get("utf16Hits"), "jwts", len(res.get("jwts", [])))
for s in res.get("samples", [])[:8]:
    print("SAMPLE", s)

def exp_of(tok):
    p = tok.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p)).get("exp")

now = int(time.time())
good = []
for t in res.get("jwts", []):
    e = exp_of(t)
    if e and e > now + 86400:
        good.append((e, t))
good.sort(reverse=True)
print("good(exp>now+1d)", len(good))
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
for e, t in good[:8]:
    body = json.dumps({"RefreshToken": t, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print("exp", e, "ERR", ex)
        continue
    ok = j.get("Success")
    v = j.get("Value") or {}
    print("exp", time.strftime("%Y-%m-%d", time.gmtime(e)), "Success", ok, "AT", (v.get("Token") or "")[:50])
    if ok and v.get("RefreshToken"):
        nrt = v["RefreshToken"]
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(nrt)
        ne = exp_of(nrt)
        print("SAVED exp", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ne)) if ne else "?")
        break
else:
    print("NO WORKING RT")