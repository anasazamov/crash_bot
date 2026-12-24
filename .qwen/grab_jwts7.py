import subprocess, re

def sh(c, t=90):
    out = subprocess.run(['adb', 'shell', 'su -c ' + repr(c)], capture_output=True, timeout=t)
    return out.stdout.decode(errors='replace')

# 1) base64-encoded JWTs (start eyJl / eyJh) anywhere in app data
print('== b64-of-JWT search ==')
r = sh("grep -rhoa 'eyJl[A-Za-z0-9+/=]\\{50,\\}' /data/data/org.xbet.client1/ 2>/dev/null | sort -u | head -5")
print(r[:1000] or '(none)')
# 2) token-ish keys in UNSECURE prefs
print('== UNSECURE keys ==')
r = sh("grep -oa 'name=\\\"[A-Za-z_]*\\\"' /data/data/org.xbet.client1/shared_prefs/org.xbet.client1UNSECURE_SHARED_PREFERENCES.xml | sort -u | grep -i 'tok\\|auth\\|user\\|refr\\|sess'")
print(r[:1500] or '(none)')
# 3) saved_config json token fields
print('== saved_config token fields ==')
r = sh("grep -oa '\\\"[A-Za-z_]*[Tt]oken[A-Za-z_]*\\\"[^,]\\{0,60\\}' /data/data/org.xbet.client1/files/260.4.0-saved_config_MAIN_v3.json | head -10")
print(r[:1500] or '(none)')