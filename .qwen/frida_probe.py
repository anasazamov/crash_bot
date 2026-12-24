import frida, time

dev = frida.get_usb_device()
proc = dev.get_process('1xBet')
pid = proc.pid
session = dev.attach(pid)

script_src = r'''
var result = {classes: [], modules: []};
Java.perform(function() {
  var re = /refresh|token|auth|user|session/i;
  Java.enumerateLoadedClasses({
    onMatch: function(name) {
      if (result.classes.length < 40 && re.test(name)) result.classes.push(name);
    },
    onComplete: function() {
      Process.enumerateModules().forEach(function(m) {
        if (/auth|token|http|ssl|net/i.test(m.name)) result.modules.push(m.name);
      });
      send(result);
    }
  });
});
'''

out = {}
def on_message(msg, data):
    global out
    if msg['type'] == 'send':
        out = msg['payload']
    else:
        print('ERR:', msg.get('description'))

script = session.create_script(script_src)
script.on('message', on_message)
script.load()
for i in range(30):
    time.sleep(1)
    if out:
        break
print('PID:', pid)
print('CLASSES:')
for c in out.get('classes', []):
    print(' ', c)
print('MODULES:')
for m in out.get('modules', []):
    print(' ', m)
session.detach()