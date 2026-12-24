import frida, time, re

d = frida.get_usb_device()
p = d.get_process("1xBet")
sess = d.attach(p.pid)

js = """
var mods = [];
Process.enumerateModules().forEach(function(m) { mods.push(m.name); });
var cls = [];
function done() { send({ modules: mods, classes: cls }); }
if (typeof Java === "undefined") {
  setTimeout(done, 300);
} else {
  Java.perform(function() {
    Java.enumerateLoadedClasses({
      onMatch: function(n) {
        if (cls.length < 60 && /refresh|token|auth|user||session/i.test(n)) cls.push(n);
      },
      onComplete: done
    });
  });
}
"""

out = {}
def cb(msg, data):
    global out
    if msg["type"] == "send":
        out = msg["payload"]
    else:
        print("ERR:", msg.get("description"))

sc = sess.create_script(js)
sc.on("message", cb)
sc.load()
for i in range(20):
    time.sleep(1)
    if out:
        break

print("PID:", p.pid)
print("JAVA_BRIDGE:", "yes" if "classes" in out and cls_seen(out) else "see below")