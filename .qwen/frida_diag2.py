import frida, sys, time

JS = r"""
Process.enumerateModules().forEach(m => {
  if (/flutter|hermes|jsc|react|art|jiagu|dexhelper|shell|bangcle|secexe|okhttp|conscrypt|ssl|crypto|node/i.test(m.name))
    send({t:"mod", n:m.name});
});
try { send({t:"art", base: Module.findBaseAddress("libart.so") ? "present" : "absent"}); } catch(e){ send({t:"art", err: String(e)}); }
try { send({t:"ssl", base: Module.findBaseAddress("libssl.so") ? "present" : "absent"}); } catch(e){ send({t:"ssl", err: String(e)}); }
try { send({t:"javacheck", avail: String(Java.available)}); } catch(e){ send({t:"javacheck", err: String(e)}); }
setTimeout(()=>{ try { send({t:"javacheck2", avail: String(Java.available)}); } catch(e){ send({t:"javacheck2", err: String(e)}); } }, 4000);
"""

def on_message(msg, data):
    if msg["type"] == "send":
        print(msg["payload"])
    else:
        print("ERR:", msg)

device = frida.get_device("f494440e0512")
pid = None
for p in device.enumerate_processes():
    if "xbet" in p.name.lower() or "1xbet" in p.name.lower():
        pid = p.pid
        break
if pid is None:
    print("APP NOT RUNNING")
    sys.exit(1)
print("pid:", pid)
session = device.attach(pid)
script = session.create_script(JS)
script.on("message", on_message)
script.load()
time.sleep(6)
session.detach()