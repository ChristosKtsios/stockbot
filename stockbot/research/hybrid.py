import sys; sys.path.insert(0,'..')
import numpy as np, pandas as pd, theories as T, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
from systems import run, metr, SPLIT
D = load_all()
TREND = [t.key for t in T.CATALOG if t.family == "Τάση"]
OSC = ["stoch", "cci", "willr", "rsi", "reversal", "uo"]
def variants(d):
    c = d.Close; s200 = c.rolling(200).mean()
    ew = np.sqrt((c.pct_change() ** 2).ewm(alpha=0.06, adjust=False).mean() * 252)
    S = T.compute_all(d, TREND + OSC)
    tr = S[TREND].mean(1); osc = S[OSC].mean(1)
    v = {}
    for tgt in (0.15, 0.20, 0.25):
        vt = (tgt / ew).clip(0, 1)
        v[f"VT{int(tgt*100)}"] = vt
        v[f"VT{int(tgt*100)} × SMA200 μισό"] = vt * np.where(c > s200, 1, 0.5)
        v[f"VT{int(tgt*100)} × τάση"] = vt * (0.5 + 0.5 * (tr > 0))
        v[f"VT{int(tgt*100)} × τάση × ταλαντ."] = vt * (0.5 + 0.25 * (tr > 0) + 0.25 * (osc >= 0))
    return v
rows = []
for k, d in D.items():
    for name, ex in variants(d).items():
        net, _ = run(d, ex); net = net.iloc[300:]
        for per, m in [("train", net.index < SPLIT), ("test", net.index >= SPLIT)]:
            x = metr(net[m])
            if x: rows.append(dict(series=k, system=name, period=per, **x))
R = pd.DataFrame(rows)
S = R.groupby(["system", "period"])[["cagr", "sharpe", "mdd", "vol"]].mean().unstack("period")
S = S.sort_values(("sharpe", "train"), ascending=False)
print(S.round(3).to_string())
print("\nΑγορά & κράτηση: Sharpe train 0.541 / test 0.530, MDD -72% / -56%")
