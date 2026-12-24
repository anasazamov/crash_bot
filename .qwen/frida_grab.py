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
function extractUtf16(addr, maxLen){
  let s='';
  for(let i=0;i<maxLen;i++){
    let u;
    try{ u=addr.add(i*2).readU16(); }catch(e){ break; }
    if(u>127) break;
    let c=String.fromCharCode(u);
    if(!isJwtChar(c)) break;
    s+=c;
  }
  return s;
}
var JWT_RE = /^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;

function doJava(){
  // (a) enumerate loaded classes matching /auth|token|refresh/i
  try {
    var classes = Java.enumerateLoadedClassesSync().filter(function(c){
      return /auth|token|refresh/i.test(c);
    });
    send({type:"classes", count: classes.length, sample: classes.slice(0,25)});
  } catch(e){ send({type:"err", where:"classes", msg:""+e}); }

  // (b) hook methods matching /refresh|token/i in those classes
  var hooked = 0;
  try {
    var all = Java.enumerateLoadedClassesSync();
    for (var i=0;i<all.length;i++){
      var cn = all[i];
      if (!/auth|token|refresh/i.test(cn)) continue;
      var cl = null;
      try { cl = Java.use(cn); } catch(e){ continue; }
      var mds = null;
      try { mds = cl.class.getDeclaredMethods(); } catch(e){ continue; }
      for (var j=0;j<mds.length;j++){
        var mn = mds[j].getName();
        if (!/refresh|token/i.test(mn)) continue;
        var ov = null;
        try { ov = cl[mn]; } catch(e){ continue; }
        if (!ov || !ov.overloads) continue;
        Object.keys(ov.overloads).forEach(function(sig){
          var ovl = ov.overloads[sig];
          ovl.implementation = function(){
            var args = [];
            for (var k=0;k<arguments.length;k++){
              var a = arguments[k], s;
              try { s = (a===null||a===undefined) ? String(a) : (""+a); } catch(e){ s="?"; }
              args.push(s.substring(0,150));
            }
            var ret;
            try { ret = ovl.apply(this, arguments); }
            catch(e){ send({type:"hook", cn:cn, mn:mn, args:args, ret:"THROW:"+e}); throw e; }
            var rs;
            try { rs = (ret===null||ret===undefined) ? String(ret) : (""+ret); } catch(e){ rs="?"; }
            send({type:"hook", cn:cn, mn:mn, args:args, ret:rs.substring(0,150)});
            return ret;
          };
          hooked++;
        });
      }
    }
  } catch(e){ send({type:"err", where:"hook", msg:""+e}); }
  send({type:"hooked", count:hooked});

}

// (c) scan rw- ranges for JWTs (ASCII + UTF-16LE "eyJ")
function doScan(pass){
    var found = {};
    var ranges = Process.enumerateRanges("rw-");
    send({type:"ranges", count: ranges.length});
    var totalBytes = 0;
    for (var i=0;i<ranges.length;i++){
      var r = ranges[i];
      if (totalBytes > 200*1024*1024) break;
      if (r.size > 50*1024*1024) continue;
      totalBytes += r.size;
      try {
        var m = Memory.scanSync(r.base, r.size, "65 79 6a");
        for (var a=0;a<m.length;a++){
          var s = extractAscii(m[a].address, 600);
          if (JWT_RE.test(s)) found[s] = 1;
        }
      } catch(e){}
      try {
        var m2 = Memory.scanSync(r.base, r.size, "65 00 79 00 6a 00");
        for (var b=0;b<m2.length;b++){
          var s2 = extractUtf16(m2[b].address, 300);
          if (JWT_RE.test(s2)) found[s2] = 1;
        }
      } catch(e){}
    }
    var cands = Object.keys(found);
    send({type:"scan", pass: pass, count: cands.length, jwts: cands});
}

if (typeof Java !== "undefined" && Java.available) {
  Java.perform(doJava);
} else {
  send({type:"nojava"});
  setTimeout(function(){
    if (typeof Java !== "undefined" && Java.available) Java.perform(doJava);
    else send({type:"nojava2"});
  }, 3000);
}
setTimeout(function(){ doScan(1); }, 12000);
setTimeout(function(){ doScan(2); }, 26000);
"""

def exp_of(tok):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get("exp")
    except Exception:
        return None

dev = frida.get_usb_device(timeout=5)
pids = [p.pid for p in dev.enumerate_processes() if "xbet" in p.name.lower() and "sandboxed" not in p.name.lower()]
print("xbet pids:", pids)
spawned = False
if pids:
    pid = pids[0]
else:
    try:
        pid = dev.spawn(["org.xbet.client1"])
        spawned = True
        print("spawned:", pid)
    except Exception as e:
        print("spawn failed:", e)
        pid = None
if pid is None:
    print("BLOCKER: org.xbet.client1 not found")
    sys.exit(1)
print("pid:", pid)
sess = dev.attach(pid)
script = sess.create_script(JS)
jwts = {}
hook_n = [0]
def on_message(msg, data):
    t = msg.get("type")
    if t == "send":
        p = msg["payload"]
        ty = p.get("type")
        if ty == "classes":
            print("classes:", p["count"], "|", ", ".join(p["sample"][:6]))
        elif ty == "hooked":
            print("hooked methods:", p["count"])
        elif ty == "hook":
            hook_n[0] += 1
            if hook_n[0] <= 10:
                print("HOOK", p["cn"], p["mn"], p["args"], "->", p["ret"][:70])
        elif ty == "ranges":
            print("ranges:", p["count"])
        elif ty == "scan":
            print("scan pass", p.get("pass"), "candidates:", p["count"])
            for j in p["jwts"]:
                jwts[j] = 1
        elif ty == "err":
            print("ERR", p.get("where"), p.get("msg"))
        elif ty == "nojava":
            print("Java VM not available yet, retrying")
        elif ty == "nojava2":
            print("Java VM never became available")
    elif t == "error":
        print("SCRIPT ERROR:", msg.get("description"))
script.on("message", on_message)
script.load()
if spawned:
    dev.resume(pid)
time.sleep(30)
print("hook calls seen:", hook_n[0])

# step 5: filter exp > now+86400, curl-test each
now = int(time.time())
rt = []
for tok in jwts:
    e = exp_of(tok)
    if e and e > now + 86400:
        rt.append((e, tok))
rt.sort(key=lambda x: -x[0])
print("unique JWTs:", len(jwts), "| exp>now+1d:", len(rt))
URL = "https://s2zg0bhwgyuuin.com/UserAuth/RefreshToken"
saved = False
for e, tok in rt[:8]:
    body = json.dumps({"RefreshToken": tok, "Language": "uz_UZ"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as ex:
        print("exp", e, "ERR", ex)
        continue
    ok = j.get("Success")
    v = j.get("Value") or {}
    print("exp", time.strftime("%Y-%m-%d", time.gmtime(e)), "Success", ok, "AT", (v.get("Token") or "")[:60])
    if ok and v.get("RefreshToken"):
        nrt = v["RefreshToken"]
        open(r"D:\Crash Bot\crash_bot\.qwen\refresh_token.txt", "w").write(nrt)
        ne = exp_of(nrt)
        print("SAVED RT exp ISO", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ne)) if ne else "?")
        saved = True
        break
if not saved:
    print("NO WORKING RT among candidates")
try:
    sess.detach()
except Exception:
    pass