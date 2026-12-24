import subprocess

def sh(c, t=60):
    out = subprocess.run(['adb', 'shell', 'su -c ' + repr(c)], capture_output=True, timeout=t)
    return out.stdout.decode(errors='replace')

# dump the secure prefs (encrypted?) and unsecure prefs token keys
print('== SECURE prefs keys ==')
print(sh("grep -o 'name=\\\"[^\\\"]*\\\"' /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml")[:1500])
print('== UNSECURE prefs: token-ish keys ==')
print(sh("grep -o 'name=\\\"[^\\\"]*[Tt]oken[^\\\"]*\\\"' /data/data/org.xbet.client1/shared_prefs/org.xbet.client1UNSECURE_SHARED_PREFERENCES.xml")[:1500])
print('== sample value around token keys ==')
print(sh("grep -o '<string name=\\\"[^\\\"]*[Tt]oken[^\\\"]*\\\">[^<]\\{0,80\\}' /data/data/org.xbet.client1/shared_prefs/org.xbet.client1UNSECURE_SHARED_PREFERENCES.xml")[:2000])