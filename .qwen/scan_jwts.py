import frida, time, json, base64, sys, urllib.request

d = frida.get_usb_device()
pids = [p.pid for p in d.enumerate_processes() if "xbet" in p.name.lower() and "sandboxed" not in p.name.lower()]
if not pids:
    print("no xbet pid"); sys.exit(1)
pid = pids[0]
print("pid", pid)
s = d.attach(pid)

JS = r"""
function isJwtChar(c){
  return (c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c==='_'||c==='-';
}
function extractFromBytes(u8, start){
  var s='';
  for(var i=start;i<u8.length;i++){
    var c=u8[i];
    if((c>=65&&c<=90)||(c>=97&&c<=122)||(c>=48&&c<=57)||c===95||c===45) s+=String.fromCharCode(c);
    else break;
  }
  return s;
}
setTimeout(function(){
  var ranges = Process.enumerateRanges("rw-");
  send({type:"ranges", count: ranges.length});
  var asciiHits=0, utfHits=0;
  var found={};
  var samples=[];
  for (var i=0;i<ranges.length;i++){
    var r=ranges[i];
    try{
      var m=Memory.scanSync(r.base, r.size, "65 79 6a"); // "eyJ"
      for(var a=0;a<m.length;a++){
        asciiHits++;
        var off = m[a].address.sub(r.base);
        var len = Math.min(1024, r.size - off);
        var u8 = new Uint8Array(m[a].address.readByteArray(len));
        var s = extractFromBytes(u8, 0);
        if(s.length>40){ found[s]=1; if(samples.length<6) samples.push(s.substring(0,180)); }
      }
    }catch(e){}
    try{
      var m2=Memory.scanSync(r.base, r.size, "65 00 79 00 6a 00"); // "eyJ" utf16le
      for(var b=0;b<m2.length;b++){
        utfHits++;
        var off2 = m2[b].address.sub(r.base);
        var len2 = Math.min(2048, r.size - off2);
        var u16 = new Uint16Array(m2[b].address.readByteArray(len2));
        var s2='';
        for(var k=0;k<u16.length;k++){
          var cc=u16[k];
          if(cc>127) break;
          var ch=String.fromCharCode(cc);
          if(isJwtChar(ch)) s2+=ch; else break;
        }
        if(s2.length>40){ found[s2]=1; if(samples.length<6) samples.push("U:"+s2.substring(0,180)); }
      }
    }catch(e){}
  }
  var cands=Object.keys(found);
  send({type:"scan", asciiHits:asciiHits, utfHits:utfHits, unique:cands.length, samples:samples, jwts:cands});
}, 200);
"""

result = {}
def on_message(msg, data):
    if msg["type"] == "send":
        result.update(msg["payload"])
        p = msg["payload"]
        if p.get("type") == "ranges":
            print("ranges:", p["count"])
        elif p.get("type") == "scan":
            print("asciiHits:", p["asciiHits"], "utfHits:", p["utfHits"], "unique:", p["unique"])
            for sm in p["samples"]:
                print("SAMPLE:", sm[:120])
    elif msg["type"] == "error":
        print("ERR:", msg.get("description"))

sc = s.create_script(JS)
sc.on("message", on_message)
sc.load()
time.sleep(75)

jwts = result.get("jwts", [])
def exp_of(tok):
    try:
        p = tok.split(".")[1]; p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get("exp")
    except Exception:
        return None

now = int(time.time())
good = [(exp_of(t), t) for t in jwts if exp_of(t) and exp_of(t) > now + 86400]
good.sort(key=lambda x: -x[0])
print("total unique:", len(jwts), "| exp>now+1d:", len(good))

URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
saved = False
for e, tok in good[:8]:
    body = json.dumps({"RefreshToken": tok, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print("exp", e, "ERR", ex); continue
    ok = j.get("Success"); v = j.get("Value") or {}
    print("exp", time.strftime("%Y-%m-%d", time.gmtime(e)), "Success", ok, "AT", (v.get("Token") or "")[:60])
    if ok and v.get("RefreshToken"):
        nrt = v["RefreshToken"]
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(nrt)
        ne = exp_of(nrt)
        print("SAVED RT exp ISO", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ne)) if ne else "?")
        saved = True; break
if not saved:
    print("NO WORKING RT")