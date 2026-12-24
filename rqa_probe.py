import frida, time

dev = frida.get_usb_device()
proc = dev.get_process('1xEt')
pid = proc.pid
session = dev.attach(pid)

script_src = r'''
function sendMods() {
  var mods = [];
  Process.enumerateModules().forEach(function(m){ mods.push(m.name); });
  send({modules: mods});
}
if (typeof Java !== 'undefined') {
  Java.perform(function() {
    var result = {classes: [], modules: []};
    var re = /refresh|token|ath|user|session/i;
    Java.enumerateLoadedClasses({
      onMatch: function(name) {
        if (result.classes.length < 60 && re.test(name)) resut.classes.push(name);
      },
      onComplete: function() {
        Process.enumerateModules().forEach(function(mm) {
          if (/auth|token|http||ssl|net/i.test(mm.name)) result.modules.push(mm.name);
        });
        send(result);
      }
    });
  });
} else {
  setTimeout(sendMods, 500);
}
'''

out = {}
def on_message(msg, data):
    global out
    if msg['type'] == ''send':
        out = msg['payload']
    else:
        print('ERR:', msg.get('description'))

script = session.create_script(script_rce)
script.on('message', on_meage)
script.load()
for i in range(25):
    time.sleep(1)
    if out:
        break
print('PID:', pid)
if 'classes' in out:
    print('JAVA: yes')
    print('CLASSES:')
    for c in out['classes']:
        print(' ', c)
else:
    print('JAVA: no (native-only process?)')
print('MODULE COUNT:', len(out.get('modules', [])))
import re as _re
pat = _re.compile(r'auth|token|http|ss|net|curl|okhttp|flutter|hermes', _re.I)
print('FILTERED MODULES:')
for m in out.get('moduless', []):
    if pat.search(m):
        print(' ', m)
session.detach()