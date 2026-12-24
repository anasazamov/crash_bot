const mod = Process.findModuleByName('libssl.so');
if(!mod){ send({err:'libssl.so not found'}); }
function findExport(name){
  if(!mod) return null;
  const exps = mod.enumerateExports();
  for(const e of exps){ if(e.name===name) return e.address; }
  return null;
}
function gzipIndex(u8){
  for(let i=0;i<u8.length-2;i++){ if(u8[i]===0x1f&&u8[i+1]===0x8b&&u8[i+2]===0x08) return i; }
  return -1;
}
function hasAscii(u8,pat){
  const p=[]; for(let k=0;k<pat.length;k++) p.push(pat.charCodeAt(k));
  for(let i=0;i<=u8.length-p.length;i++){ let ok=true; for(let j=0;j<p.length;j++){ if(u8[i+j]!==p[j]){ok=false;break;} } if(ok) return true; }
  return false;
}
function abToB64(ab){
  const u8=new Uint8Array(ab);
  let s='';
  const chunk=0x8000;
  for(let i=0;i<u8.length;i+=chunk){ s+=String.fromCharCode.apply(null,u8.subarray(i,i+chunk)); }
  return btoa(s);
}
function hook(name){
  const addr=findExport(name);
  if(!addr){ send({err:'no export '+name}); return; }
  const isRead = (name==='SSL_read');
  Interceptor.attach(addr,{
    onEnter(args){ this.buf=args[1]; this.maxlen=args[2].toInt32(); this.isRead=isRead; },
    onLeave(rv){
      try{
        let len = this.isRead ? rv.toInt32() : this.maxlen;
        if(len<=0||len>200000) return;
        const ab=this.buf.readByteArray(len);
        const u8=new Uint8Array(ab);
        const gi=gzipIndex(u8);
        const rt=hasAscii(u8,'RefreshToken');
        const jwt=hasAscii(u8,'eyJ');
        const http=hasAscii(u8,'HTTP/');
        if(gi>=0||rt||jwt||http){ send({dir:name,len:len,gzip:gi,rt:rt,jwt:jwt,http:http,b64:abToB64(ab)}); }
      }catch(e){}
    }
  });
  send({hooked:name});
}
hook('SSL_write');
hook('SSL_read');
send({ready:true});