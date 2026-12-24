import frida, time, sys
d = frida.get_usb_device()
pids = [p.pid for p in d.enumerate_processes() if "xbet" in p.name.lower() and "sandboxed" not in p.name.lower()]
if not pids:
    print("no xbet pid"); sys.exit(1)
pid = pids[0]
print("pid", pid)
s = d.attach(pid)
JS = r"""
setTimeout(function(){
  var ranges = Process.enumerateRanges("rw-");
  var pats = {"eyJ":"65 79 6a", "xbet":"78 62 65 74", "http":"68 74 74 70", "Lorg/":"4c 6f 72 67 2f", "RefreshToken":"52 65 66 72 65 73 68 54 6f 6b 65 6e"};
  var out = {};
  var totalBytes = 0;
  for (var i=0;i<ranges.length;i++){ totalBytes += ranges[i].size; }
  send({type:"meta", ranges: ranges.length, totalMB: Math.round(totalBytes/1048576)});
  for (var name in pats){
    var cnt = 0;
    for (var j=0;j<ranges.length;j++){
      try { cnt += Memory.scanSync(ranges[j].base, ranges[j].size, pats[name]).length; } catch(e){}
    }
    out[name] = cnt;
  }
  send({type:"counts", counts: out});
}, 200);
"""
res = {}
def on_message(msg, data):
    if msg["type"] == "send":
        p = msg["payload"]
        if p.get("type") == "meta":
            print("ranges:", p["ranges"], "totalMB:", p["totalMB"])
        elif p.get("type") == "counts":
            print("COUNTS:", p["counts"])
    elif msg["type"] == "error":
        print("ERR:", msg.get("description"))
sc = s.create_script(JS)
sc.on("message", on_message)
sc.load()
time.sleep(40)