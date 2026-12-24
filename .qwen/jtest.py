import frida, time
d = frida.get_usb_device()
pid = [p.pid for p in d.enumerate_processes() if "xbet" in p.name.lower()][0]
print("pid", pid)
s = d.attach(pid)
sc = s.create_script("""
send({
  modown: Object.getOwnPropertyNames(Module),
  fen: typeof Module.findExportByName,
  mods: Process.enumerateModules().length,
  libart: Process.enumerateModules().some(function(m){return m.name==="libart.so"}),
  e: typeof Java
});
""")
sc.on("message", lambda m, d: print(m))
sc.load()
time.sleep(2)