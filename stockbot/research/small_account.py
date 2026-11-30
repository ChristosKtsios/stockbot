"""Χαρτοφυλάκιο για μικρό λογαριασμό με λίγες δωρεάν συναλλαγές: λιγότερες μετοχές / σπανιότερη αναδιάρθρωση."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
D = load_all(); SPLIT = pd.Timestamp("2014-01-01")
STOCKS = [k for k in D if k not in ("SPY_L", "IWM_L", "EEM_L", "USO_L", "BNO_L", "SPX")]
C = pd.DataFrame({k: D[k].Close for k in STOCKS}).sort_index(); C = C[C.index >= "2000-01-01"]
R = C.pct_change(fill_method=None)
idx = (1 + R.mean(1).fillna(0)).cumprod(); mkt_ok = idx > idx.rolling(200, min_periods=150).mean()

def strat(n_picks, freq, target=0.20, expo_rule="rebalance", cost_pct=0.0):
    ends = C.groupby([C.index.year, (C.index.month - 1) // (3 if freq == "Q" else 1)]).tail(1).index
    ends = set(ends)
    w = pd.Series(0.0, index=C.columns); expo = 0.0
    W, E, trades = [], [], 0
    port_ret_hist = []
    for i, t in enumerate(C.index):
        if i > 0:
            g = float((W[-1] * R.iloc[i].fillna(0)).sum()); port_ret_hist.append(g)
        if t in ends and i > 260:
            m = (C.iloc[i - 21] / C.iloc[i - 252] - 1)[C.iloc[i].notna() & C.iloc[i - 252].notna()].dropna()
            if len(m) >= n_picks:
                new = pd.Series(0.0, index=C.columns); new[m.nlargest(n_picks).index] = 1 / n_picks
                # ρίσκο: μεταβλητότητα του νέου καλαθιού στις τελευταίες 60 ημέρες
                rv = (R.iloc[i - 60:i + 1][new[new > 0].index].mean(1)).std() * np.sqrt(252)
                new_expo = min(1.0, target / rv) if rv > 0 else 1.0
                new_expo *= 1.0 if mkt_ok.iloc[i] else 0.5
                changed = ((new > 0) != (w > 0)).sum()          # μετοχές που μπαίνουν/βγαίνουν
                if abs(new_expo - expo) >= 0.10:
                    trades += int((new > 0).sum() + (w > 0).sum() - changed)  # αλλαγή μεγέθους στις υπόλοιπες
                    expo_now = new_expo
                else:
                    expo_now = expo
                trades += int(changed)
                w, expo = new, expo_now
        W.append(w * expo); E.append(expo)
    W = pd.DataFrame(W, index=C.index)
    gross = (W.shift(1).fillna(0) * R.fillna(0)).sum(1)
    turn = W.diff().abs().sum(1).fillna(0)
    net = gross - turn * cost_pct
    act = W.shift(1).sum(1) > 0
    return net[act], trades / (act.sum() / 252)

def st(x):
    eq = (1 + x).cumprod(); y = len(x) / 252
    return f"Sharpe {np.sqrt(252) * x.mean() / x.std():.2f} · απόδοση {eq.iloc[-1] ** (1 / y) - 1:+.1%} · μέγ.πτώση {(eq / eq.cummax() - 1).min():.0%}"
print("Κάθε παραλλαγή: εκπαίδευση 1999–2013 | έλεγχος 2014–2026 | συναλλαγές/έτος (κόστος 0,1% εδώ)")
for n in (3, 5, 8):
    for f in ("M", "Q"):
        net, tpy = strat(n, f, cost_pct=0.001)
        print(f"  {n} μετοχές, {'μηνιαία' if f == 'M' else 'ανά τρίμηνο'}: {st(net[net.index < SPLIT])} | {st(net[net.index >= SPLIT])} | {tpy:.0f} συναλλ./έτος")
bench = R.mean(1)[R.notna().sum(1) >= 5]
print(f"  Ίσα βάρη σε όλες: {st(bench[(bench.index >= '2000-12-29') & (bench.index < SPLIT)])} | {st(bench[bench.index >= SPLIT])}")
