function findExport(modName, expName){
  var m = Process.findModuleByName(modName);
  if (!m) throw new Error('module ' + modName + ' not loaded');
  if (typeof m.getExportByName === 'function') { try { return m.getExportByName(expName); } catch(e){} }
  if (typeof m.findExportByName === 'function') { try { return m.findExportByName(expName); } catch(e){} }
  try {
    var ex = m.enumerateExports();
    for (var i = 0; i < ex.length; i++) if (ex[i].name === expName) return ex[i].address;
  } catch(e){}
  return null;
}
function hook(name, onEnter, onLeave){
  var p = findExport('libssl.so', name);
  if (!p) { send({t:'ERR', d:'export not found: ' + name}); return; }
  Interceptor.attach(p, {onEnter: onEnter, onLeave: onLeave});
}
hook('SSL_write',
  function(a){ try{var s=a[1].readUtf8String(a[2].toInt32());
    if(s&&s.indexOf('RefreshToken')!==-1) send({t:'TX',d:s});}catch(e){} });
hook('SSL_read',
  function(a){ this.b=a[1]; },
  function(r){ try{var n=r.toInt32(); if(n>0){var s=this.b.readUtf8String(n);
    if(s&&s.indexOf('RefreshToken')!==-1) send({t:'RX',d:s});}}catch(e){} });