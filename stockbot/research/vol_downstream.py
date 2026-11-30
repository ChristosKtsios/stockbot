import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings("ignore")
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from data_lib import load_all
from vol_research import features   # ίδιες συναρτήσεις
P = pd.read_pickle("vol_panel.pkl"); M = pickle.load(open("vol_models.pkl", "rb"))
H = 20; tr, te = P[P.period == "train"], P[P.period == "test"]
print("== Εύρος (ασύμμετρο, ποσοστημόρια z στο train) ==")
for m in ["ewma", "har"]:
    z_tr = tr.fwd / np.sqrt(tr[m] * H); z_te = te.fwd / np.sqrt(te[m] * H)
    q = np.quantile(z_tr, [0.025, 0.16, 0.84, 0.975])
    c68 = ((z_te > q[1]) & (z_te < q[2])).mean(); c95 = ((z_te > q[0]) & (z_te < q[3])).mean()
    width = (np.exp(q[3] * np.sqrt(te[m] * H)) - np.exp(q[0] * np.sqrt(te[m] * H))).mean()
    print(f"  {m:<5} q={q.round(3)} | κάλυψη test 68%→{c68:.3f} 95%→{c95:.3f} | μέσο πλάτος 95%: {width:.3f}")
print("== Κίνδυνος πτώσης >10% ==")
y = lambda Q: (Q.fmdd < -0.10).astype(int)
for m in ["ewma", "har"]:
    X = lambda Q: np.c_[np.log(Q[m] * 252) / 2]
    lr = LogisticRegression().fit(X(tr), y(tr)); p = lr.predict_proba(X(te))[:, 1]
    print(f"  {m:<5} AUC test {roc_auc_score(y(te), p):.3f}  coef {lr.coef_.round(3)} {lr.intercept_.round(3)}")
# στόχευση μεταβλητότητας με HAR vs EWMA
print("== Στόχευση μεταβλητότητας 20% (band 10%) ==")
D = load_all()
def band(t, b=0.10):
    out = np.zeros(len(t)); cur = 0.0
    for i, x in enumerate(np.nan_to_num(t.values)):
        if abs(x - cur) >= b: cur = x
        out[i] = cur
    return pd.Series(out, index=t.index)
X4 = ["har_d", "har_w", "har_m", "har_q"]
rows = []
for k, d in D.items():
    F = features(d); r = d.Close.pct_change().fillna(0)
    har = np.exp(M["har"].predict(np.log(F[X4].clip(lower=1e-10)).fillna(np.log(1e-4))) + M["adj"])
    vols = {"ewma": np.sqrt(F.ewma * 252), "har": pd.Series(np.sqrt(har * 252), index=d.index)}
    okshare = F.ok_share
    for m, v in vols.items():
        e = band((0.20 / v).clip(0, 1)).shift(1).fillna(0)
        net = (r * e - e.diff().abs().fillna(0) * 0.001).iloc[300:]
        for per, msk in [("train", net.index < "2014-01-01"), ("test", net.index >= "2014-01-01")]:
            x = net[msk]
            if len(x) < 250 or okshare.iloc[300:][msk].mean() < 0.9: continue
            eq = (1 + x).cumprod()
            rows.append(dict(series=k, model=m, period=per, sharpe=np.sqrt(252) * x.mean() / x.std(),
                             mdd=(eq / eq.cummax() - 1).min(), vol=x.std() * np.sqrt(252)))
R = pd.DataFrame(rows)
print(R.groupby(["model", "period"])[["sharpe", "mdd", "vol"]].mean().unstack().round(3))
w = R.pivot_table(index=["series", "period"], columns="model", values="sharpe")
print("HAR καλύτερο Sharpe σε:", (w.har > w.ewma).groupby(level=1).mean().round(2).to_dict())
