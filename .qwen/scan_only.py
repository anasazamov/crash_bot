import frida, time, json

JS = r"""
function arrayBufferToString(buf) {
  const u8 = new Uint8Array(buf);
  let s = '';
  const CHUNK = 0x8000;
  for (let i = 0; i < u8.length; i += CHUNK) {
    s += String.fromCharCode.apply(null, u8.subarray(i, i + CHUNK));
  }
  return s;
}
function b64urlDecode(s) {
  s = s.replace(/-/g, '+').replace(/_/g, '/');
  while (s.length % 4) s += '=';
  return decodeURIComponent(escape(atob(s)));
}
function scan() {
  const seen = {};
  const results = [];
  const ranges = Process.enumerateRanges('rw-');
  send({ type: 'ranges', count: ranges.length });
  for (const r of ranges) {
    try {
      const buf = r.base.readByteArray(Math.min(r.size, 8 * 1024 * 1024));
      const s = arrayBufferToString(buf);
      let idx = 0;
      while ((idx = s.indexOf('eyJ', idx)) !== -1) {
        let end = idx;
        while (end < s.length && /[A-Za-z0-9_\-\.]/.test(s.charAt(end))) end++;
        let tok = s.slice(idx, end).replace(/\.+$/, '');
        if (tok.length >= 50 && !seen[tok]) {
          seen[tok] = true;
          let exp = null;
          try {
            const p = tok.split('.')[1];
            exp = JSON.parse(b64urlDecode(p)).exp || null;
          } catch (e) {}
          results.push({ tok: tok, exp: exp });
        }
        idx = end;
      }
    } catch (e) {}
  }
  send({ type: 'scan', count: results.length, jwts: results.slice(0, 60) });
}
setTimeout(function () { send({ type: 'java', t: typeof Java }); }, 500);
[5000, 20000, 40000].forEach(function (t) {
  setTimeout(scan, t);
});
"""

import subprocess
out = subprocess.run(['adb', 'shell', 'pidof', 'org.xbet.client1'],
                     capture_output=True, text=True).stdout.strip()
pid = int(out.split()[0]) if out else None
print('pid:', pid, flush=True)
if pid is None:
    subprocess.run(['adb', 'shell', 'monkey', '-p', 'org.xbet.client1',
                    '-c', 'android.intent.category.LAUNCHER', '1'],
                   capture_output=True)
    import time as _t; _t.sleep(8)
    out = subprocess.run(['adb', 'shell', 'pidof', 'org.xbet.client1'],
                         capture_output=True, text=True).stdout.strip()
    pid = int(out.split()[0]) if out else None
    print('pid after launch:', pid, flush=True)
d = frida.get_usb_device()
s = d.attach(pid)
sc = s.create_script(JS)
sc.on('message', lambda m, x: print(json.dumps(m), flush=True))
sc.load()
time.sleep(75)