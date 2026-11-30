"""Έλεγχος αντοχής ΧΩΡΙΣ αλλαγή ρυθμίσεων: δουλεύει το σύστημα και με «γειτονικές» ρυθμίσεις,
άλλες μετοχές, άλλες περιόδους και διπλάσιο κόστος; Αν ναι, δεν είναι τύχη/overfitting."""
import os, sys
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import portfolio_engine as PE
from data_lib import load_all
D = load_all()
data = {k: v for k, v in D.items() if k.isupper() and "_" not in k and k != "SPX" and len(v) > 1000}
data = {k: v[v.index >= "1999-01-01"] for k, v in data.items()}
print("μετοχές:", len(data))

def sh(x): return np.sqrt(252) * x.mean() / x.std()
def mdd(x): e = (1 + x).cumprod(); return (e / e.cummax() - 1).min()
def one(dd, **kw):
    r = PE.simulate(dd, **kw); n, b = r["net"], r["bench"]
    return sh(n), sh(b), mdd(n), mdd(b)

print("\n1) Γειτονικές ρυθμίσεις (όλη η περίοδος) — Sharpe / μέγ.πτώση, σύστημα vs ίσα βάρη")
rows = []
for tv in (0.15, 0.20, 0.25):
    for n_picks, freq in ((None, "M"), (5, "M"), (3, "Q"), (5, "Q")):
        for filt in (True, False):
            s, sb, m, mb = one(data, target_vol=tv, n_picks=n_picks, freq=freq, market_filter=filt)
            rows.append((tv, n_picks or "1/3", freq, filt, s, sb, m, mb))
R = pd.DataFrame(rows, columns=["στόχος", "μετοχές", "συχν.", "φίλτρο", "Sharpe", "Sharpe ίσα", "πτώση", "πτώση ίσα"])
print(R.round(2).to_string(index=False))
print(f"  → καλύτερο Sharpe από ίσα βάρη σε {(R.Sharpe > R['Sharpe ίσα']).mean():.0%} των {len(R)} παραλλαγών, "
      f"μικρότερη πτώση σε {(R['πτώση'] > R['πτώση ίσα']).mean():.0%}")

print("\n2) Τυχαία μισά της λίστας μετοχών (40 φορές) — μήπως φταίνε συγκεκριμένες μετοχές;")
rng = np.random.default_rng(0); keys = sorted(data); res = []
for _ in range(40):
    sub = {k: data[k] for k in rng.choice(keys, len(keys) // 2, replace=False)}
    res.append(one(sub))
X = np.array(res)
print(f"  Sharpe: σύστημα διάμεσος {np.median(X[:,0]):.2f} vs ίσα {np.median(X[:,1]):.2f}; καλύτερο σε {(X[:,0] > X[:,1]).mean():.0%}")
print(f"  Μέγ. πτώση: σύστημα διάμεσος {np.median(X[:,2]):.0%} vs ίσα {np.median(X[:,3]):.0%}; μικρότερη σε {(X[:,2] > X[:,3]).mean():.0%}")

print("\n3) Ανά περίοδο 3 ετών (προεπιλογή) — σταθερότητα στον χρόνο")
r = PE.simulate(data); n, b = r["net"], r["bench"]
for y0 in range(2000, 2026, 3):
    a, z = f"{y0}", f"{y0+2}-12-31"
    if len(n[a:z]) > 200:
        print(f"  {y0}-{min(y0+2, 2026)}: Sharpe {sh(n[a:z]):5.2f} vs {sh(b[a:z]):5.2f} | πτώση {mdd(n[a:z]):5.0%} vs {mdd(b[a:z]):5.0%}")

print("\n4) Τριπλάσιο κόστος (0,3%)")
s, sb, m, mb = one(data, cost=0.003)
print(f"  Sharpe {s:.2f} vs {sb:.2f} | πτώση {m:.0%} vs {mb:.0%}")
