'use strict';
function scanModules(){
  var found=[];
  Process.enumerateModules().forEach(function(m){
    var exps; try{exps=m.enumerateExports();}catch(e){return;}
    var ssl=exps.filter(function(e){return /^SSL_(read|write|do_handshake)$/.test(e.name);});
    if(ssl.length) found.push({mod:m.name, syms:ssl.map(function(e){return e.name;})});
  });
  send({t:'SCAN', found:found});
}
var hooked=0;
function hookAll(){
  Process.enumerateModules().forEach(function(m){
    var exps; try{exps=m.enumerateExports();}catch(e){return;}
    exps.forEach(function(e){
      if(e.name==='SSL_write'||e.name==='SSL_read'){
        try{
          Interceptor.attach(e.address,{
            onEnter:function(args){ this.buf=args[1]; this.isWrite=(e.name==='SSL_write'); },
            onLeave:function(rv){
              var n=rv.toInt32(); if(n<=0) return;
              var take=Math.min(n,4000); var body='';
              try{ body=this.buf.readUtf8String(take)||''; }catch(err){ body=''; }
              var head=body.substring(0,120);
              send({t:'SSL', mod:m.name, dir:this.isWrite?'W':'R', n:n, jwt:(body.indexOf('eyJ')>=0), rt:(body.indexOf('RefreshToken')>=0), head:head});
            }
          });
          hooked++;
        }catch(err){}
      }
    });
  });
  send({t:'INFO', msg:'hooked '+hooked+' SSL fns across all modules'});
}
function hookDlopen(){
  try{
    var addr=Module.findExportByName(null,'android_dlopen_ext')||Module.findExportByName(null,'dlopen');
    if(!addr) return;
    Interceptor.attach(addr,{
      onEnter:function(args){ try{this.p=args[0].readUtf8String();}catch(e){this.p=null;} },
      onLeave:function(){ if(this.p&&/ssl|crypto|conscrypt|boring|tls|network/i.test(this.p)) send({t:'DLOPEN', lib:this.p}); }
    });
  }catch(e){ send({t:'INFO', msg:'dlopen hook skipped: '+e}); }
}
scanModules(); hookAll(); hookDlopen();
setTimeout(function(){ try{ send({t:'JAVA', available:Java.available, ver:Java.androidVersion}); }catch(e){ send({t:'JAVA', err:''+e}); } },4000);