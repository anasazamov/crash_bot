import re, subprocess
xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
for tag in ('value_keyset__', 'key_keyset__'):
    m = re.search(tag + r'">([0-9a-f]+)<', xml)
    h = m.group(1)
    print(tag, 'len_hex', len(h))
    print(h)
    print('---')