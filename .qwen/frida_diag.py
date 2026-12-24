import frida, sys, json, base64, time, urllib.request

JS = r"""
function isJwtChar(c){
  return (c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||c==='_'||c==='-'||c==='.';
}
function extractAscii(addr, maxLen){
  let s='';
  for(let i=0;i<maxLen;i++){
    let c;
    try{ c=String.fromCharCode(addr.add(i).readU8()); }catch(e){ break; }
    if(!isJwtChar(c)) break;
    s+=c;
  }
  return s;
}
var JWT_RE = /^eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}$/;
var javaAvail = false;
try { javaAvail = (typeof Java !== "undefined" && Java.available); } catch(e){}
send({type:"info", java: javaAvail});
if (javaAvail) {
  try {
    var classes = Java.enumerateLoadedClassesSync().filter(function(c){ return /auth|token|refresh/i.test(c); });
    send({type:"classes", count: classes.length, sample: classes.slice(0,15)});
    var hooked = 0;
    for (var i=0;i<classes.length && i<200;i++){
      var cl=null; try{ cl=Java.use(classes[i]); }catch(e){ continue; }
      var mds=null; try{ mds=cl.class.getDeclaredMethods(); }catch(e){ continue; }
      for (var j=0;j<mds.length;j++){
        var mn=mds[j].getName();
        if(!/refresh|token/i.test(mn)) continue;
        var ov=null; try{ ov=cl[mn]; }catch(e){ continue; }
        if(!ov||!ov.overloads) continue;
        Object.keys(ov.overloads).forEach(function(sig){
          var ovl=ov.overloads[sig];
          ovl.implementation=function(){
            var args=[];
            for(var k=0;k<arguments.length;k++){ var s; try{s=""+arguments[k];}catch(e){s="?";} args.push(s.substring(0,150)); }
            var ret; try{ ret=ovl.apply(this,arguments); }catch(e){ send({type:"hook",cn:classes[i],mn:mn,args:args,ret:"THROW"}); throw e; }
            var rs; try{ rs=(ret===null||ret===undefined)?String(ret):""+ret; }catch(e){ rs="?"; }
            send({type:"hook",cn:classes[i],mn:mn,args:args,ret:rs.substring(0,150)});
            return ret;
          };
          hooked++;
        });
      }
    }
    send({type:"hooked", count: hooked});
  } catch(e){ send({type:"err", where:"java", msg:""+e}); }
}
// unlimited scan, all rw- ranges
var found = {};
var ranges = Process.enumerateRanges("rw-");
var scanned = 0;
for (var i=0;i<ranges.length;i++){
  var r = ranges[i];
  try {
    var m = Memory.scanSync(r.base, r.size, "65 79 6a");
    scanned += r.size;
    for (var a=0;a<m.length;a++){
      var s = extractAscii(m[a].address, 800);
      if (JWT_RE.test(s)) found[s]=1;
    }
  } catch(e){}
}
send({type:"scan", scannedMB: Math.round(scanned/1048576), jwts: Object.keys(found)});
"""

def exp_of(tok):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get("exp")
    except Exception:
        return None

dev = frida.get_usb_device(timeout=5)
procs = [p for p in dev.enumerate_processes() if "xbet" in p.name.lower()]
print("xbet procs:", [(p.pid, p.name) for p in procs])

all_jwts = {}
for p in procs:
    print("=== pid", p.pid, p.name)
    try:
        sess = dev.attach(p.pid)
    except Exception as e:
        print("  attach failed:", e)
        continue
    script = sess.create_script(JS)
    local = []
    def on_message(msg, data, local=local):
        t = msg.get("type")
        if t == "send":
            pl = msg["payload"]; ty = pl.get("type")
            if ty == "info": print("  java:", pl["java"])
            elif ty == "classes": print("  classes:", pl["count"], pl["sample"][:5])
            elif ty == "hooked": print("  hooked:", pl["count"])
            elif ty == "hook": print("  HOOK", pl["cn"], pl["mn"], str(pl["args"])[:100], "->", pl["ret"][:60])
            elif ty == "scan":
                print("  scanned MB:", pl["scannedMB"], "jwts:", len(pl["jwts"]))
                local.extend(pl["jwts"])
            elif ty == "err": print("  ERR", pl.get("where"), pl.get("msg"))
        elif t == "error":
            print("  SCRIPT ERROR:", str(msg.get("description"))[:200])
    script.on("message", on_message)
    try:
        script.load()
    except Exception as e:
        print("  load failed:", e)
    time.sleep(8)
    try: sess.detach()
    except Exception: pass
    for j in local: all_jwts[j] = 1

print("total unique JWTs:", len(all_jwts))
now = int(time.time())
rt = []
for tok in all_jwts:
    e = exp_of(tok)
    if e and e > now + 86400:
        rt.append((e, tok))
rt.sort(key=lambda x: -x[0])
print("exp>now+1d:", len(rt))
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
saved = False
for e, tok in rt[:10]:
    body = json.dumps({"RefreshToken": tok, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print("exp", e, "ERR", ex); continue
    ok = j.get("Success"); v = j.get("Value") or {}
    print("exp", time.strftime("%Y-%m-%d", time.gmtime(e)), "Success", ok, "AT", (v.get("Token") or "")[:50])
    if ok and v.get("RefreshToken"):
        nrt = v["RefreshToken"]
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(nrt)
        ne = exp_of(nrt)
        print("SAVED RT exp ISO", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ne)) if ne else "?")
        saved = True
        break
if not saved:
    print("NONE")