Java.perform(function() {
  const classMatches = [];
  Java.enumerateLoadedClasses({
    onMatch: function(name) {
      if (/auth|token|refresh/i.test(name)) classMatches.push(name);
    },
    onComplete: function() {
      send({type:'classes', n: classMatches.length, sample: classMatches.slice(0, 60)});
      let hooked = 0;
      for (const cn of classMatches) {
        if (hooked >= 200) break;
        let C;
        try { C = Java.use(cn); } catch (e) { continue; }
        let methods;
        try { methods = C.class.getDeclaredMethods(); } catch (e) { continue; }
        for (let i = 0; i < methods.length; i++) {
          const mn = methods[i].getName();
          if (!/refresh|token/i.test(mn)) continue;
          try {
            const ov = C[mn];
            if (!ov) continue;
            ov.implementation = function() {
              let args = '';
              try {
                args = Array.prototype.slice.call(arguments).map(function(a) {
                  try { return String(a); } catch(e) { return '?'; }
                }).join('|');
              } catch(e) {}
              let ret = '';
              try { ret = String(this[mn].apply(this, arguments)); } catch(e) { ret = '?'; }
              send({type:'call', cls: cn, m: mn, args: args.substring(0,150), ret: ret.substring(0,150)});
              return ret;
            };
            hooked++;
          } catch (e) {}
        }
      }
      send({type:'hooked', n: hooked});
      setTimeout(function() {
        const cands = {};
        const JWT_CH = /^[A-Za-z0-9_\-\.]+$/;
        function extract(addr, is16) {
          let s = '';
          let i = addr;
          const step = is16 ? 2 : 1;
          for (let k = 0; k < 2000; k++) {
            let ch;
            if (is16) {
              const c = i.readU16();
              if (c === 0) break;
              ch = String.fromCharCode(c);
            } else {
              ch = String.fromCharCode(i.readU8());
            }
            if (!JWT_CH.test(ch)) break;
            s += ch;
            i = i.add(step);
          }
          if (/^eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$/.test(s)) cands[s] = 1;
        }
        let ranges = [];
        try { ranges = Process.enumerateRanges('rw-'); } catch (e) {}
        for (const r of ranges) {
          try {
            const hits = Memory.scanSync(r.base, r.size, '65795a');
            for (const h of hits) extract(h.address, false);
          } catch (e) {}
          try {
            const hits = Memory.scanSync(r.base, r.size, '650079006a00');
            for (const h of hits) extract(h.address, true);
          } catch (e) {}
        }
        send({type:'scan', n: Object.keys(cands).length, candidates: Object.keys(cands)});
      }, 12000);
    }
  });
});