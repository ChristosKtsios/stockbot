"""Κατάταξη μετοχών μεταξύ τους (cross-sectional), μηνιαία αναδιάρθρωση."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
D = load_all()
STOCKS = [k for k in D if k not in ("SPY_L", "IWM_L", "EEM_L", "USO_L", "BNO_L", "SPX")]
C = pd.DataFrame({k: D[k].Close for k in STOCKS}).sort_index()
C = C[C.index >= "1999-01-01"]
R1 = C.pct_change(fill_method=None)
me = C.groupby([C.index.year, C.index.month]).tail(1).index           # τέλος μήνα
def factors(t):
    i = C.index.get_loc(t)
    if i < 260: return None
    c = C.iloc[: i + 1]
    f = pd.DataFrame(index=C.columns)
    f["mom"] = c.iloc[-22] / c.iloc[-253] - 1                          # 12-1
    f["lowvol"] = -R1.iloc[i - 62: i + 1].std()                       # χαμηλή μεταβλητότητα (Ang et al. 2006)
    f["rev"] = -(c.iloc[-1] / c.iloc[-22] - 1)                         # αναστροφή 1 μήνα
    f["h52"] = c.iloc[-1] / c.iloc[-252:].max()                        # κοντά σε υψηλό 52 εβδ.
    f["trend"] = (c.iloc[-1] > c.iloc[-200:].mean()).astype(float)
    return f.dropna()
rows = []
for a, b in zip(me[:-1], me[1:]):
    f = factors(a)
    if f is None or len(f) < 8: continue
    fwd = (C.loc[b] / C.loc[a] - 1).reindex(f.index).dropna()
    f = f.loc[fwd.index]
    z = (f - f.mean()) / f.std().replace(0, 1)
    f["combo"] = z[["mom", "lowvol", "h52"]].mean(1)
    f["combo_rev"] = z[["mom", "lowvol", "h52", "rev"]].mean(1)
    for k in ["mom", "lowvol", "rev", "h52", "combo", "combo_rev"]:
        ic = f[k].rank().corr(fwd.rank())
        n = max(len(f) // 3, 3)
        top = fwd[f[k].nlargest(n).index].mean(); bot = fwd[f[k].nsmallest(n).index].mean()
        rows.append(dict(date=b, factor=k, ic=ic, top=top, bottom=bot, ew=fwd.mean(), n=len(f)))
X = pd.DataFrame(rows); X["period"] = np.where(X.date < pd.Timestamp("2014-01-01"), "train", "test")
def summ(g):
    m = len(g); ann = lambda x: (1 + x).prod() ** (12 / m) - 1
    sh = lambda x: np.sqrt(12) * x.mean() / x.std()
    return pd.Series(dict(μήνες=m, μετοχές=g.n.mean(), IC=g.ic.mean(), t_IC=g.ic.mean() / g.ic.std() * np.sqrt(m),
                          top_ετήσια=ann(g.top), όλες_ετήσια=ann(g.ew), bottom_ετήσια=ann(g.bottom),
                          Sharpe_top=sh(g.top), Sharpe_όλες=sh(g.ew), top_νικά_μήνες=(g.top > g.ew).mean()))
S = X.groupby(["factor", "period"]).apply(summ)
pd.set_option("display.width", 220); print(S.round(3).to_string())
X.to_csv("xsection_eval.csv", index=False)
