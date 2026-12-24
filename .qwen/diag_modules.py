import frida
d = frida.get_usb_device()
s = d.attach('org.xbet.client1')
sc = s.create_script("""
var mods = Process.enumerateModules();
var out = [];
for (var i = 0; i < mods.length; i++) {
  var m = mods[i];
  var sslEx = [];
  try {
    var ex = m.enumerateExports();
    for (var j = 0; j < ex.length; j++) {
      if (/SSL_(read|write)|BIO|conscrypt|tls/i.test(ex[j].name)) sslEx.push(ex[j].name);
    }
  } catch(e){}
  if (sslEx.length) out.push(m.name + ' (' + m.path + '): ' + sslEx.slice(0,12).join(','));
}
send(out);
""")
res = []
sc.on('message', lambda m, dta: res.append(m))
sc.load()
import time; time.sleep(2)
for m in res:
    if m.get('type') == 'send':
        for line in m['payload']:
            print(line)
    else:
        print(m)
s.detach()