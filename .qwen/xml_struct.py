import re, subprocess, base64
xml = subprocess.run(['adb', 'shell', 'su', '-c',
    'cat /data/data/org.xbet.client1/shared_prefs/org.xbet.client1SECURE_SHARED_PREFERENCES.xml'],
    capture_output=True, text=True).stdout
print('XML total len', len(xml))
# Show all <string ...> tags' name attributes (truncated) and value lengths
tags = re.findall(r'<string name="([^"]*)">([^<]*)</string>', xml)
print('num string entries', len(tags))
for name, val in tags[:8]:
    print('NAME[:40]=', repr(name[:40]), 'NAMElen', len(name), 'VALlen', len(val), 'VAL[:30]=', repr(val[:30]))
print('...')
# Also show any non-string tags
others = re.findall(r'<(\w+)[^>]*>', xml)
from collections import Counter
print('tag types', Counter(others))