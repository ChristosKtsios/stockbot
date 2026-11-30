import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, warnings, json; warnings.filterwarnings("ignore")
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
import forecast as F, theories as T
from data_lib import load_all
H = 20; rows = []
for k, d in load_all().items():
    hv = F.har_vol(d)
    if hv is None: continue
    s = hv * np.sqrt(H / 252)
    v20 = d.Close.pct_change().rolling(20).std() * np.sqrt(252)
    vr = (v20 / v20.rolling(252, min_periods=60).median()).fillna(1).clip(0.2, 5)
    X = pd.DataFrame({"z": np.log(d.Close.shift(-H) / d.Close) / s, "lhv": np.log(hv), "lvr": np.log(vr), "h52": T.high_52w(d),
                      "drop": (d.Close[::-1].rolling(H).min()[::-1].shift(-1) / d.Close - 1 < -0.10).astype(float), "vr": vr})
    rows.append(X.iloc[300:].dropna())
P = pd.concat(rows)
QS = [0.025, 0.16, 0.84, 0.975]; EDGES = [-np.inf, 0.8, 1.25, np.inf]
def fit(Tr):
    lr = LogisticRegression(C=1.0).fit(Tr[["lhv", "lvr", "h52"]], Tr["drop"])
    p = lr.predict_proba(Tr[["lhv", "lvr", "h52"]])[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.005, y_max=0.95).fit(p, Tr["drop"])
    g = pd.cut(Tr.vr, EDGES, labels=False); qb = {i: np.quantile(Tr.z[g == i], QS).tolist() for i in range(3)}
    return lr, iso, qb
def evaluate(lr, iso, qb, Te, label):
    p = lr.predict_proba(Te[["lhv", "lvr", "h52"]])[:, 1]; pc = iso.predict(p)
    g = pd.cut(Te.vr, EDGES, labels=False).fillna(1).astype(int); M = np.vstack([qb[i] for i in g])
    c68 = ((Te.z > M[:, 1]) & (Te.z < M[:, 2])).mean(); c95 = ((Te.z > M[:, 0]) & (Te.z < M[:, 3])).mean()
    for nm, pp in [("logistic", p), ("+isotonic", pc)]:
        b = pd.cut(pp, [0, .1, .2, .3, .4, 1]); t = pd.DataFrame({"p": pp, "y": Te["drop"].values}).groupby(b).agg(pred=("p", "mean"), real=("y", "mean"))
        print(f"{label} {nm:<10} AUC {roc_auc_score(Te['drop'], pp):.3f} Brier {brier_score_loss(Te['drop'], pp):.4f} | "
              + " ".join(f"{r.pred:.2f}→{r.real:.2f}" for r in t.itertuples()))
    print(f"{label} εύρος ανά καθεστώς: 68%→{c68:.3f} 95%→{c95:.3f}")
for cut, label in [("2014-01-01", "train<2014 · test 2014+"), ("2020-01-01", "train<2020 · test 2020+")]:
    lr, iso, qb = fit(P[P.index < cut]); evaluate(lr, iso, qb, P[P.index >= cut], label)
# τελικό μοντέλο σε ΟΛΑ τα δεδομένα (η μέθοδος επιβεβαιώθηκε παραπάνω)
lr, iso, qb = fit(P)
json.dump({"risk_coef": lr.coef_[0].tolist(), "risk_const": float(lr.intercept_[0]),
           "iso_x": iso.X_thresholds_.tolist(), "iso_y": iso.y_thresholds_.tolist(),
           "range_q_by_vr": {str(k): v for k, v in qb.items()}, "vr_edges": [0.8, 1.25]}, open("final_params.json", "w"), indent=1)
print("τελικά:", lr.coef_.round(3), lr.intercept_.round(3), {k: np.round(v, 3).tolist() for k, v in qb.items()})
