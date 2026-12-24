import re, os, base64
p = os.path.expandvars(r'%TEMP%\secure_prefs.xml')
t = open(p, encoding='utf-8', errors='replace').read()
entries = re.findall(r'<string name="([^"]+)">([^<]*)</string>', t)
print("total string entries:", len(entries))
for name, val in entries:
    if 'keyset' in name:
        print("KEYSET:", name, "| first30:", val[:30])
others = [(name, val) for name, val in entries if 'keyset' not in name]
lens = sorted(((len(v), n, v) for n, v in others), reverse=True)
print("non-keyset count:", len(others))
print("top5 value lengths:", [l for l, _, _ in lens[:5]])
print("longest first40:", lens[0][2][:40], "| len:", lens[0][0])
big = [x for x in lens if x[0] > 600]
print("entries >600:", [(x[0], x[2][:40]) for x in big])