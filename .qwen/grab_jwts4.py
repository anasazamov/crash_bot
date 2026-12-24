import base64, json, subprocess, time

now = time.time()
# base64-encoded JWT starts with ZXlK (for 'eyJ'); also try generic long b64 blobs in prefs
cmds = {
 'b64jwt': "su -c \"grep -rhoa 'ZXlK[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*\\.[A-Za-z0-9_-]*' /data/data/org.xbet.client1/ 2>/dev/null | sort -u | head -20\"",
 'prefs_list': "su -c \"ls -la /data/data/org.xbet.client1/shared_prefs/ /data/data/org.xbet.client1/files/ 2>/dev/null\"",
}
for name, c in cmds.items():
    try:
        out = subprocess.run(['adb', 'shell', c], capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        print(name, 'TIMEOUT'); continue
    raw = out.stdout.decode(errors='replace')
    print(f'== {name}')
    print(raw[:3000])