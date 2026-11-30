import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
D = load_all(); SPLIT = pd.Timestamp("2014-01-01")
STOCKS = [k for k in D if k not in ("SPY_L","IWM_L","EEM_L","USO_L","BNO_L","SPX")]
C = pd.DataFrame({k: D[k].Close for k in STOCKS}).sort_index(); C = C[C.index >= "2000-01-01"]
R = C.pct_change(fill_method=None)
def stats(x):
    x = x.dropna(); eq = (1 + x).cumprod()
    return dict(cagr=eq.iloc[-1] ** (252 / len(x)) - 1, sharpe=np.sqrt(252) * x.mean() / x.std(), mdd=(eq / eq.cummax() - 1).min())
# (β) ίσα βάρη vs αντίστροφη μεταβλητότητα (μηνιαία αναδιάρθρωση)
me = C.groupby([C.index.year, C.index.month]).tail(1).index
vol = R.rolling(63).std()
W_eq, W_iv = pd.DataFrame(0.0, index=C.index, columns=C.columns), pd.DataFrame(0.0, index=C.index, columns=C.columns)
for a in me:
    avail = C.loc[a].notna() & vol.loc[a].notna() & (C.loc[:a].notna().sum() > 260)
    if avail.sum() < 5: continue
    W_eq.loc[a, avail] = 1 / avail.sum()
    iv = 1 / vol.loc[a, avail]; W_iv.loc[a, avail] = iv / iv.sum()
for W, name in [(W_eq, "Ίσα βάρη"), (W_iv, "Αντίστροφη μεταβλητότητα")]:
    W = W.replace(0, np.nan).ffill().fillna(0)
    W = W.where(C.notna(), 0); W = W.div(W.sum(1).replace(0, np.nan), axis=0)
    p = (W.shift(1) * R.fillna(0)).sum(1); p = p[W.shift(1).sum(1) > 0]
    print(f"{name:<28} train {stats(p[p.index<SPLIT])} \n{'':<28} test  {stats(p[p.index>=SPLIT])}")
# (γ) φίλτρο αγοράς: έκθεση στόχευσης μεταβλητότητας × (αγορά > SMA200 ? 1 : x)
mkt = D["SPY_L"].Close; mk_ok = (mkt > mkt.rolling(200).mean())
rows = []
for k in STOCKS:
    d = D[k]; r = d.Close.pct_change().fillna(0)
    ew = np.sqrt((r ** 2).ewm(alpha=0.06, adjust=False).mean() * 252); vt = (0.2 / ew).clip(0, 1)
    ok = mk_ok.reindex(d.index).ffill()
    for x in (1.0, 0.5, 0.0):
        e = (vt * np.where(ok.fillna(True), 1, x)).shift(1).fillna(0)
        net = (r * e - e.diff().abs().fillna(0) * 0.001)
        net = net[(net.index >= "2000-01-01") & (net.index <= "2021-03-31")]
        for per, m in [("train", net.index < SPLIT), ("test", net.index >= SPLIT)]:
            if m.sum() > 250: rows.append(dict(x=x, period=per, **stats(net[m])))
print("\nΦίλτρο αγοράς (SPY<SMA200 → έκθεση × x):")
print(pd.DataFrame(rows).groupby(["x", "period"]).mean().unstack().round(3))
