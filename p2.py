import glob, os
Q = r"D:\Crash Bot\crash_bot"
p = Q + r"\.qwen\token_hunt.py"
s = open(p, encoding="utf-8").read()
a = '[__import__("glob").glob(QEN + "/*.txt")]'
b = '[]'
if a in s:
    s = s.replace(a, b)
# rebuild list line generically
lines = s.split("\n")
out = []
for ln in lines:
    if ln.startswith("for fn in ["):
        out.append('FILES = sorted(glob.glob(QWEN + "/*.txt"))')
        out.append('FILES += sorted(glob.glob(QWEND + "/*.json"))')
        out.append("for p0 in FILES:")
        out.append("    fn = os.path.basename(p0)")
    elif ln.strip().startswith("p = os.path.join("):
        continue
    else:
        out.append(ln)
s = "\n".join(out)
open(p, "w", encoding="utf-8", newline="").write(s)
print("patched2")