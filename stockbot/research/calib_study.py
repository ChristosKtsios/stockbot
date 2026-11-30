import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, warnings, json; warnings.filterwarnings("ignore")
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
import forecast as F
from data_lib import load_all
from audit_forecast import risk_series   # ίδιοι τύποι με την εφαρμογή
H = 20; rows = []
for k, d in load_all().items():
    hv = F.har_vol(d)
    if hv is None: continue
    s = hv * np.sqrt(H / 252)
    v20 = d.Close.pct_change().rolling(20).std()
    vr = (v20 / v20.rolling(252, min_periods=60).median())
    X = pd.DataFrame({"z": np.log(d.Close.shift(-H) / d.Close) / s, "risk": risk_series(d, hv),
                      "drop": (d.Close[::-1].rolling(H).min()[::-1].shift(-1) / d.Close - 1 < -0.10).astype(float),
                      "vr": vr, "lvol": np.log(hv), "series": k})
    rows.append(X.iloc[300:].dropna())
P = pd.concat(rows); tr, te = P[P.index < "2014-01-01"], P[P.index >= "2014-01-01"]

print("=== Κίνδυνος: βαθμονόμηση isotonic στο train ===")
iso = IsotonicRegression(out_of_bounds="clip", y_min=0.005, y_max=0.95).fit(tr.risk, tr['drop'])
for name, p in [("πριν", te.risk), ("μετά", iso.predict(te.risk))]:
    b = pd.cut(p, [0, .05, .1, .2, .3, .4, .5, 1])
    g = pd.DataFrame({"p": p, "y": te['drop']}).groupby(b).agg(πρόβλεψη=("p", "mean"), πραγματικό=("y", "mean"), n=("y", "size"))
    print(f"\n{name}: AUC {roc_auc_score(te['drop'], p):.3f} · Brier {brier_score_loss(te['drop'], p):.4f}"); print(g.round(3).to_string())
b = pd.cut(tr.risk, [0, .05, .1, .2, .3, .4, .5, 1])
print("\n(train, πριν)"); print(tr.groupby(b).agg(πρόβλεψη=("risk", "mean"), πραγματικό=("drop", "mean")).round(3).to_string())

print("\n=== Εύρος: ποσοστημόρια ανάλογα με το καθεστώς μεταβλητότητας (μαθαίνονται στο train) ===")
QS = [0.025, 0.16, 0.84, 0.975]
def cov(X, qfun):
    lo95, lo68, hi68, hi95 = qfun(X)
    return ((X.z > lo68) & (X.z < hi68)).mean(), ((X.z > lo95) & (X.z < hi95)).mean()
base_q = np.quantile(tr.z, QS)
print("Ενιαία (σημερινή):", [f"{c:.3f}" for c in cov(te, lambda X: base_q)])
for col, edges in [("vr", [0, 0.8, 1.25, 99]), ("lvol", list(np.quantile(tr.lvol, [0, 1/3, 2/3, 1])))]:
    edges[0], edges[-1] = -np.inf, np.inf
    tb = pd.cut(tr[col], edges, labels=False); qb = {g: np.quantile(tr.z[tb == g], QS) for g in range(3)}
    def qf(X, col=col, edges=edges, qb=qb):
        g = pd.cut(X[col], edges, labels=False).fillna(1).astype(int)
        M = np.vstack([qb[i] for i in g]); return M[:, 0], M[:, 1], M[:, 2], M[:, 3]
    print(f"Ανά {col}:", [f"{c:.3f}" for c in cov(te, qf)], {g: np.round(v, 2).tolist() for g, v in qb.items()})
    teb = pd.cut(te[col], edges, labels=False)
    for g in range(3):
        sub = te[teb == g]
        print(f"   ομάδα {g}: σημερινή {[round(c,3) for c in cov(sub, lambda X: base_q)]} → νέα {[round(c,3) for c in cov(sub, qf)]} (n={len(sub)})")
json.dump({"iso_x": iso.X_thresholds_.tolist(), "iso_y": iso.y_thresholds_.tolist()}, open("iso_risk.json", "w"))
