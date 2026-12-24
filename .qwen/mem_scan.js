'use strict';
function valid(s){ return s.length>40 && /^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(s); }
function extractAscii(u8,i){ var s=''; for(var j=i;j<u8.length;j++){ var c=u8[j]; if((c>=65&&c<=90)||(c>=97&&c<=122)||(c>=48&&c<=57)||c===45||c===95||c===46){s+=String.fromCharCode(c);}else{break;} } return s; }
function extractUtf16(u8,i){ var s=''; for(var j=i;j+1<u8.length;j+=2){ var lo=u8[j],hi=u8[j+1]; if(hi!==0)break; if((lo>=65&&lo<=90)||(lo>=97&&lo<=122)||(lo>=48&&lo<=57)||lo===45||lo===95||lo===46){s+=String.fromCharCode(lo);}else{break;} } return s; }
function scanMemory(){
  var found={};
  var ranges=Process.enumerateRanges('r--');
  ranges.forEach(function(r){
    if(r.size>256*1024*1024) return;
    var base=r.base,size=r.size,CH=4*1024*1024;
    for(var off=0;off<size;off+=CH){
      var len=Math.min(CH,size-off); var buf;
      try{buf=base.add(off).readByteArray(len);}catch(e){continue;}
      var u8=new Uint8Array(buf);
      for(var i=0;i+6<=u8.length;i++){
        if(u8[i]===0x65&&u8[i+1]===0x79&&u8[i+2]===0x4a){ var s=extractAscii(u8,i); if(valid(s))found[s]=1; }
        if(u8[i]===0x65&&u8[i+1]===0x00&&u8[i+2]===0x79&&u8[i+3]===0x00&&u8[i+4]===0x4a&&u8[i+5]===0x00){ var s2=extractUtf16(u8,i); if(valid(s2))found[s2]=1; }
      }
    }
  });
  return Object.keys(found);
}
setTimeout(function(){
  send({t:'INFO', msg:'starting scan'});
  var jwts=scanMemory();
  send({t:'COUNT',count:jwts.length});
  jwts.forEach(function(s){send({t:'JWT',s:s});});
  send({t:'DONE'});
}, 15000);