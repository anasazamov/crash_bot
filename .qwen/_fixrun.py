import glob
p = r"D:\Crash Bot\crash_bot/.qwen/token_hunt.py"
s = open(p, encoding="utf-8").read()
out = []
for l in s.split("\n"):
    if l.startswith("for fn in ["):
        out.append('for fn in sorted(__GG(QWEN + "/*.txt")) + sorted(__GG(QWEN + "/*.json")):')
    else:
        out.append(l)
ns = {"__GG": glob.glob}
exec(compile("\n".join(out), p, "exec"), ns)
print("FIXRUN DONE")