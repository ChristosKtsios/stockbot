"""Υπολογίζει όλες τις θεωρίες + μελλοντικές αποδόσεις για όλες τις σειρές → panel.pkl"""
import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, theories as T
from data_lib import load_all
SPLIT = pd.Timestamp("2014-01-01")
rows = []
for k, d in load_all().items():
    S = T.compute_all(d)
    c = d.Close
    r1 = c.pct_change()
    S["ret1"] = r1.shift(-1)                       # απόδοση ΑΥΡΙΟ (για backtest)
    for h in (5, 20, 60):
        S[f"fwd{h}"] = c.shift(-h) / c - 1
    S["fvol20"] = r1[::-1].rolling(20).std()[::-1].shift(-1) * np.sqrt(252)   # μελλοντική μεταβλητότητα
    S["fmdd20"] = (c[::-1].rolling(20).min()[::-1].shift(-1) / c - 1)          # χειρότερη πτώση 20 ημερών
    S["vol20"] = r1.rolling(20).std() * np.sqrt(252)
    S["ewvol"] = np.sqrt((r1 ** 2).ewm(alpha=0.06, adjust=False).mean() * 252)  # RiskMetrics λ=0.94
    S["series"] = k
    S = S.iloc[300:]                                # warm-up δεικτών
    S["period"] = np.where(S.index < SPLIT, "train", "test")
    rows.append(S)
P = pd.concat(rows)
P.index.name = "date"
P.to_pickle("panel.pkl")
print(P.shape, P.groupby("period").size().to_dict(), P.series.nunique(), "σειρές")
