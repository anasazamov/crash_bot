import frida, time
d = frida.get_usb_device()
s = d.attach(32151)
sc = s.create_script(r"""
var counts = {w:0, r:0};
var samples = 0;
function hook(name, isW){
  var m = Process.findModuleByName('libssl.so');
  var p = null;
  try { p = m.getExportByName(name); } catch(e){}
  if (!p) { send({t:'ERR', d:'no '+name}); return; }
  Interceptor.attach(p, {
    onEnter: function(a){
      this.buf = a[1]; this.len = a[2].toInt32();
      if (isW) counts.w++;
    },
    onLeave: function(r){
      if (!isW) {
        var n = r.toInt32();
        if (n > 0) counts.r++;
        if (samples < 8) {
          samples++;
          var len = isW ? this.len : r.toInt32();
          var hex = '', txt = '';
          try { hex = this.buf.hexString().substring(0, 120); } catch(e){ hex='?'; }
          try { txt = this.buf.readUtf8String(Math.min(len, 120)); } catch(e){ txt='<non-utf8>'; }
          send({t:'SAMPLE', d:(isW?'W':'R')+' len='+len+' hex='+hex+' txt='+txt});
        }
      }
    }
  });
}
hook('SSL_write', true);
hook('SSL_read', false);
send({t:'INFO', d:'diag hooks on'});
setInterval(function(){ send({t:'CNT', d:'w='+counts.w+' r='+counts.r}); }, 3000);
""")
res = []
sc.on('message', lambda m, x: res.append(m))
sc.load()
time.sleep(25)
for m in res:
    if m.get('type') == 'send':
        print(m['payload'].get('t'), str(m['payload'].get('d'))[:200])
    else:
        print(m)
s.detach()