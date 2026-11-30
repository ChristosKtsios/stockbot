import sys; sys.path.insert(0,'..')
import numpy as np, pandas as pd, theories as T, warnings; warnings.filterwarnings("ignore")
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, brier_score_loss
P = pd.read_pickle("panel.pkl").dropna(subset=["fwd20", "fmdd20", "ewvol"])
K = [t.key for t in T.CATALOG]
P["vol_ratio"] = P.vol20 / P.groupby("series").vol20.transform(lambda s: s.rolling(252, min_periods=60).median())
P["vol_ratio"] = P.vol_ratio.fillna(1.0)
FEAT = K + ["ewvol", "vol_ratio"]
tr, te = P[P.period == "train"], P[P.period == "test"]
mu, sd = tr[FEAT].mean(), tr[FEAT].std().replace(0, 1)
Z = lambda X: ((X[FEAT] - mu) / sd).values

targets = {"Άνοδος σε 20 ημέρες": lambda X: (X.fwd20 > 0).astype(int),
           "Πτώση >10% μέσα σε 20 ημέρες": lambda X: (X.fmdd20 < -0.10).astype(int)}
for name, f in targets.items():
    ytr, yte = f(tr), f(te)
    print(f"\n=== {name}  (βάση: train {ytr.mean():.1%}, test {yte.mean():.1%}) ===")
    for mname, m in [("Λογιστική (L2)", LogisticRegression(C=0.05, max_iter=2000)),
                     ("Gradient boosting", HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=500, l2_regularization=1.0))]:
        m.fit(Z(tr), ytr)
        ptr, pte = m.predict_proba(Z(tr))[:, 1], m.predict_proba(Z(te))[:, 1]
        print(f"  {mname:<18} AUC train {roc_auc_score(ytr, ptr):.3f} | test {roc_auc_score(yte, pte):.3f} | Brier test {brier_score_loss(yte, pte):.4f} (βάση {brier_score_loss(yte, np.full(len(yte), ytr.mean())):.4f})")
        if mname.startswith("Λογ"):
            coef = pd.Series(m.coef_[0], index=FEAT).sort_values()
            print("    πιο αρνητικά:", ", ".join(f"{k} {v:+.2f}" for k, v in coef.head(5).items()))
            print("    πιο θετικά:  ", ", ".join(f"{k} {v:+.2f}" for k, v in coef.tail(5).items()))
    # μόνο μεταβλητότητα (σημείο αναφοράς)
    for col in ["ewvol"]:
        print(f"  Μόνο {col:<13} AUC test {roc_auc_score(yte, te[col] * (1 if 'Πτώση' in name else -1)):.3f}")

# ---- πρόγνωση εύρους με EWMA (RiskMetrics) ----
for per, X in [("train", tr), ("test", te)]:
    s = X.ewvol * np.sqrt(20 / 252)
    lr = np.log1p(X.fwd20)
    print(f"\nΕύρος {per}: εντός ±1σ {np.mean(lr.abs() < s):.1%} (ιδανικό 68,3%), εντός ±2σ {np.mean(lr.abs() < 2*s):.1%} (ιδανικό 95,4%)")
