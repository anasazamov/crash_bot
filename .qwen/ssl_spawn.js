'use strict';

function findExport(modName, expName){
  var m = Process.findModuleByName(modName);
  if (!m) return null;
  if (typeof m.getExportByName === 'function') { try { var p = m.getExportByName(expName); if (p) return p; } catch(e){} }
  if (typeof m.findExportByName === 'function') { try { var q = m.findExportByName(expName); if (q) return q; } catch(e){} }
  try {
    var ex = m.enumerateExports();
    for (var i = 0; i < ex.length; i++) if (ex[i].name === expName) return ex[i].address;
  } catch(e){}
  return null;
}

// ---- gzip inflate via libz (best-effort) ----
var PSZ = Process.pointerSize; // 8 on arm64
var OFF_NEXT_IN = 0;
var OFF_AVAIL_IN = PSZ;
var OFF_NEXT_OUT = 2 * PSZ;
var OFF_AVAIL_OUT = 3 * PSZ;
var ZS_SIZE = 12 * PSZ + 32; // generous

var inflateInit2Fn = null, inflateFn = null, inflateEndFn = null;
try {
  var zmod = Process.findModuleByName('libz.so');
  if (!zmod) zmod = Process.findModuleByName('libz.so.1');
  if (zmod) {
    inflateInit2Fn = findExport('libz.so', 'inflateInit2_') || findExport('libz.so.1', 'inflateInit2_');
    if (!inflateInit2Fn) {
      // enumerate fallback for libz.so.1
      try {
        var ex = zmod.enumerateExports();
        for (var i = 0; i < ex.length; i++) {
          if (!inflateInit2Fn && ex[i].name === 'inflateInit2_') inflateInit2Fn = ex[i].address;
          if (!inflateFn && ex[i].name === 'inflate') inflateFn = ex[i].address;
          if (!inflateEndFn && ex[i].name === 'inflateEnd') inflateEndFn = ex[i].address;
        }
      } catch(e){}
    }
    if (!inflateFn) inflateFn = findExport('libz.so', 'inflate') || findExport('libz.so.1', 'inflate');
    if (!inflateEndFn) inflateEndFn = findExport('libz.so', 'inflateEnd') || findExport('libz.so.1', 'inflateEnd');
  }
} catch(e){}

var OUT_CAP = 4 * 1024 * 1024;

function gunzip(buf){
  try {
    if (!inflateInit2Fn || !inflateFn || !inflateEndFn) return null;
    if (buf.length < 18) return null;
    var b0 = buf[0] & 0xff, b1 = buf[1] & 0xff;
    if (b0 !== 0x1f || b1 !== 0x8b) return null; // not gzip
    var zs = Memory.alloc(ZS_SIZE);
    zs.add(OFF_NEXT_IN).writePointer(buf);
    zs.add(OFF_AVAIL_IN).writeU32(buf.length);
    var out = Memory.alloc(OUT_CAP);
    zs.add(OFF_NEXT_OUT).writePointer(out);
    zs.add(OFF_AVAIL_OUT).writeU32(OUT_CAP);
    var rc = inflateInit2Fn(zs, 31); // 31 = gzip auto-detect
    if (rc !== 0) return null;
    inflateFn(zs, 4); // Z_FINISH
    var outLen = OUT_CAP - zs.add(OFF_AVAIL_OUT).readU32();
    inflateEndFn(zs);
    if (outLen === 0) return null;
    return out.readUtf8String(outLen);
  } catch(e){ return null; }
}

function decode(buf){
  try {
    var gz = gunzip(buf);
    if (gz !== null) return gz;
    return buf.readUtf8String();
  } catch(e){
    try { return buf.readUtf8String(); } catch(e2){ return null; }
  }
}

function want(s){
  return s && (s.indexOf('eyJ') !== -1 || s.indexOf('RefreshToken') !== -1 || s.indexOf('Token') !== -1);
}

var hookedKeys = {};

function hookAddr(modName, addr, isWrite){
  Interceptor.attach(addr, {
    onEnter: function(a){
      try {
        this.buf = a[1];
        this.len = a[2].toInt32();
        if (isWrite && this.len > 0) {
          var s = decode(this.buf);
          if (want(s)) send({t:'TX', d:s});
        }
      } catch(e){}
    },
    onLeave: function(r){
      if (isWrite) return;
      try {
        var n = r.toInt32();
        if (n <= 0) return;
        var s = decode(this.buf);
        if (want(s)) send({t:'RX', d:s});
      } catch(e){}
    }
  });
}

function findExportIn(mod, name){
  try {
    var ex = mod.enumerateExports();
    for (var i = 0; i < ex.length; i++) if (ex[i].name === name) return ex[i].address;
  } catch(e){}
  return null;
}

function scanAndHook(){
  var mods = Process.enumerateModules();
  var hits = [];
  for (var i = 0; i < mods.length; i++) {
    var m = mods[i];
    var pw = findExportIn(m, 'SSL_write');
    var pr = findExportIn(m, 'SSL_read');
    if (pw) {
      var kw = m.name + ':SSL_write';
      if (!hookedKeys[kw]) { hookedKeys[kw] = 1; hookAddr(m.name, pw, true); hits.push(m.name + '!W'); }
    }
    if (pr) {
      var kr = m.name + ':SSL_read';
      if (!hookedKeys[kr]) { hookedKeys[kr] = 1; hookAddr(m.name, pr, false); hits.push(m.name + '!R'); }
    }
  }
  if (hits.length) send({t:'INFO', d:'hooked: ' + hits.join(',')});
}

scanAndHook();
setTimeout(scanAndHook, 2000);
setTimeout(scanAndHook, 8000);
setTimeout(scanAndHook, 20000);
send({t:'INFO', d:'hooks installed, libz=' + (inflateInit2Fn ? 'yes' : 'no') + ' ptrSize=' + PSZ});