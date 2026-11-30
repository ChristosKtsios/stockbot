import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, theories as T
P = pd.read_pickle("panel.pkl")
KEYS = [t.key for t in T.CATALOG]

def strat_stats(g, k):
    """long όταν σκορ>0 (εκτέλεση επόμενη μέρα), μετρικά ανά σειρά."""
    pos = (g[k] > 0).astype(float)
    trades = pos.diff().abs().fillna(0)
    r = g.ret1.fillna(0) * pos - trades * 0.001
    sh = np.sqrt(252) * r.mean() / r.std() if r.std() > 0 else 0
    eq = (1 + r).cumprod(); mdd = (eq / eq.cummax() - 1).min()
    h = g.ret1.fillna(0); shh = np.sqrt(252) * h.mean() / h.std()
    eqh = (1 + h).cumprod(); mddh = (eqh / eqh.cummax() - 1).min()
    return sh, shh, mdd, mddh, pos.mean()

res = []
for per in ["train", "test"]:
    Q = P[P.period == per]
    groups = list(Q.groupby("series"))
    for k in KEYS:
        ics, shs, shhs, mdds, mddhs, expo = [], [], [], [], [], []
        for _, g in groups:
            if len(g) < 500 or g[k].std() == 0:
                continue
            ics.append(g[k].corr(g.fwd20, method="spearman"))
            a = strat_stats(g, k); shs.append(a[0]); shhs.append(a[1]); mdds.append(a[2]); mddhs.append(a[3]); expo.append(a[4])
        # διαφορά απόδοσης θετικό vs αρνητικό σήμα, μη επικαλυπτόμενα δείγματα (κάθε 20η μέρα)
        nz = Q.groupby("series", group_keys=False).apply(lambda g: g.iloc[::20])
        pos, neg = nz.loc[nz[k] > 0, "fwd20"], nz.loc[nz[k] < 0, "fwd20"]
        spread = pos.mean() - neg.mean()
        se = np.sqrt(pos.var() / max(len(pos), 1) + neg.var() / max(len(neg), 1))
        vr = Q.loc[Q[k] < 0, "fvol20"].mean() / Q.loc[Q[k] > 0, "fvol20"].mean()
        res.append(dict(theory=k, period=per, IC=np.nanmean(ics), IC_pos=np.mean(np.array(ics) > 0),
                        spread20=spread, t=spread / se if se > 0 else 0, sharpe=np.mean(shs), sharpe_hold=np.mean(shhs),
                        mdd=np.mean(mdds), mdd_hold=np.mean(mddhs), expo=np.mean(expo), volratio=vr))
R = pd.DataFrame(res)
R.to_csv("theory_eval.csv", index=False)
W = R.pivot(index="theory", columns="period")
out = pd.DataFrame({
    "οικογένεια": [T.BY_KEY[k].family for k in W.index],
    "IC_train": W[("IC", "train")], "IC_test": W[("IC", "test")],
    "t_train": W[("t", "train")], "t_test": W[("t", "test")],
    "Sharpe_test": W[("sharpe", "test")], "MDD_test": W[("mdd", "test")],
    "vol(-)/vol(+)": W[("volratio", "test")],
}, index=W.index).sort_values("IC_test", ascending=False)
pd.set_option("display.width", 200)
print(out.round(3).to_string())
print("\nΑγορά&κράτηση: Sharpe train %.2f test %.2f | MDD test %.0f%%" % (
    R[R.period=="train"].sharpe_hold.iloc[0], R[R.period=="test"].sharpe_hold.iloc[0], 100*R[R.period=="test"].mdd_hold.iloc[0]))
