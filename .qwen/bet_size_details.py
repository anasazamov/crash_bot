import json, statistics, sys, io
sys.path.insert(0, r"D:\Crash Bot\crash_bot\src")
mod = __import__(chr(109)+chr(117)+chr(108)+chr(116)+chr(105)+chr(112)+chr(108)+chr(105)+chr(101)+chr(114)+chr(95)+chr(100)+chr(101)+chr(109)+chr(111)+chr(46)+chr(115)+chr(116)+chr(114)+chr(97)+chr(116)+chr(101)+chr(103)+chr(121)+chr(46)+chr(101)+chr(100)+chr(103)+chr(101)+chr(95)+chr(97)+chr(117)+chr(100)+chr(105)+chr(116), fromlist=[chr(115)])
spearman = mod.spearman

data = json.load(open(r"D:\Crash Bot\crash_bot\.qwen\regime_rounds.json"))
out = io.StringIO()

def w(s=""): out.write(s + "\n")

f = [r["f"] for r in data]
bu = [r["bu"] for r in data]
bx = [r["bx"] for r in data]
ts = [r["ts"] for r in data]

# 1. Spearman
rho_bu, p_bu = spearman(bu, f)
rho_bx, p_bx = spearman(bx, f)
w(f"Spearman bu vs f: rho={rho_bu:.6f}, p={p_bu:.3e}")
w(f"Spearman bx vs f: rho={rho_bx:.6f}, p={p_bx:.3e}")

# 2. Quintile tables
def quintiles(vals):
    s = sorted(vals)
    n = len(s)
    return [s[int(n * i / 5)] for i in range(1, 5)]  # cut points

def quintile_report(vals, label):
    cuts = quintiles(vals)
    w(f"\n{label} quintile cut points: {cuts}")
    w(f"{label} quintile | n | mean f | median f")
    idx = sorted(range(len(vals)), key=lambda i: vals[i])
    # assign quintiles by sorted position
    n = len(idx)
    means = []
    for q in range(5):
        seg = idx[n * q // 5: n * (q + 1) // 5]
        sub = [f[i] for i in seg]
        m = statistics.mean(sub)
        md = statistics.median(sub)
        means.append(m)
        w(f"  Q{q+1}: n={len(seg)}, mean_f={m:.4f}, median_f={md:.4f}")
    return means

m_bu = quintile_report(bu, "bu")
m_bx = quintile_report(bx, "bx")

# 3. f>=2 subset
sub = [i for i in range(len(f)) if f[i] >= 2.0]
w(f"\nSubset f>=2: n={len(sub)}")
rho_bu2, p_bu2 = spearman([bu[i] for i in sub], [f[i] for i in sub])
rho_bx2, p_bx2 = spearman([bx[i] for i in sub], [f[i] for i in sub])
w(f"Subset Spearman bu vs f: rho={rho_bu2:.6f}, p={p_bu2:.3e}")
w(f"Subset Spearman bx vs f: rho={rho_bx2:.6f}, p={p_bx2:.3e}")

def quintile_means_subset(vals, idxs, label):
    cuts = quintiles([vals[i] for i in idxs])
    order = sorted(idxs, key=lambda i: vals[i])
    n = len(order)
    means = []
    for q in range(5):
        seg = order[n * q // 5: n * (q + 1) // 5]
        means.append(statistics.mean(f[i] for i in seg))
    w(f"{label} (f>=2) quintile mean f: " + ", ".join(f"{m:.4f}" for m in means))

quintile_means_subset(bu, sub, "bu")
quintile_means_subset(bx, sub, "bx")

# 4. Half split by ts (list is already chronological; verify ts sorted)
sorted_ok = all(ts[i] <= ts[i + 1] for i in range(0, len(ts) - 1, 100))
w(f"\nts sorted (sampled check): {sorted_ok}")
half = len(data) // 2
rho1, p1 = spearman(bu[:half], f[:half])
rho2, p2 = spearman(bu[half:], f[half:])
w(f"First half bu vs f: rho={rho1:.6f}, p={p1:.3e} (n={half})")
w(f"Second half bu vs f: rho={rho2:.6f}, p={p2:.3e} (n={len(data)-half})")
rho1x, p1x = spearman(bx[:half], f[:half])
rho2x, p2x = spearman(bx[half:], f[half:])
w(f"First half bx vs f: rho={rho1x:.6f}, p={p1x:.3e}")
w(f"Second half bx vs f: rho={rho2x:.6f}, p={p2x:.3e}")

txt = out.getvalue()
open(r"D:\Crash Bot\crash_bot\.qwen\bet_size_details.txt", "w").write(txt)
print(txt)