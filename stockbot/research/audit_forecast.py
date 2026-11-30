"""Έλεγχος του forecast.py ΟΠΩΣ ΤΡΕΧΕΙ στην εφαρμογή, σε ιστορικά δεδομένα (μόνο περίοδος ελέγχου 2014+)."""
import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import forecast as F, theories as T
from data_lib import load_all
D = load_all(); H = 20
rng = np.random.default_rng(0)

def risk_series(d, hv):
    """Ίδιοι τύποι με το forecast.drop_risk, για όλες τις ημέρες."""
    v20 = d.Close.pct_change().rolling(20).std() * np.sqrt(252)
    vr = (v20 / v20.rolling(252, min_periods=60).median()).fillna(1).clip(0.2, 5)
    a, b, c = F.PARAMS["risk_coef"]
    z = a * np.log(hv) + b * np.log(vr) + c * T.high_52w(d) + F.PARAMS["risk_const"]
    return 1 / (1 + np.exp(-z))

if __name__ == "__main__":
    rows, mism = [], 0
    for k, d in D.items():
        hv = F.har_vol(d)
        if hv is None:
            print("χωρίς αξιόπιστα OHLC:", k); continue
        rs = risk_series(d, hv)
        # 1) ίδιο αποτέλεσμα με την κανονική forecast() σε τυχαίες ημερομηνίες;
        idx = np.arange(400, len(d) - 1)
        for i in rng.choice(idx, 3, replace=False):
            fc = F.forecast(d.iloc[: i + 1])
            if abs(fc["vol"] - hv.iloc[i]) > 1e-9 or abs(fc["drop_risk"] - rs.iloc[i]) > 1e-9:
                mism += 1
        s = hv * np.sqrt(H / 252); q = F.PARAMS["range_q"]
        fwd = np.log(d.Close.shift(-H) / d.Close)
        fmin = d.Close[::-1].rolling(H).min()[::-1].shift(-1) / d.Close - 1
        X = pd.DataFrame({"z": fwd / s, "risk": rs, "drop": (fmin < -0.10).astype(float), "series": k})
        X = X[(X.index >= "2014-01-01")].dropna()
        rows.append(X)
    print("Αποκλίσεις vectorized vs forecast():", mism)
    A = pd.concat(rows)
    q = F.PARAMS["range_q"]
    A["in68"] = A.z.between(q[1], q[2]); A["in95"] = A.z.between(q[0], q[3])
    print(f"\nΣΥΝΟΛΟ 2014+: εντός 68% = {A.in68.mean():.1%} · εντός 95% = {A.in95.mean():.1%} · n={len(A)}")
    print("\nΑνά έτος:"); print(A.groupby(A.index.year)[["in68", "in95"]].mean().round(3).T.to_string())
    print("\nΑνά σειρά (χειρότερες 5 στο 95%):"); print(A.groupby("series")[["in68", "in95"]].mean().sort_values("in95").head(5).round(3).to_string())
    print(f"\nΑσυμμετρία: κάτω από το εύρος 95% = {100 * (A.z < q[0]).mean():.1f}%, πάνω = {100 * (A.z > q[3]).mean():.1f}% (ιδανικό 2,5 / 2,5)")
    b = pd.cut(A.risk, [0, .05, .1, .2, .3, .4, .5, 1])
    print("\nΒαθμονόμηση κινδύνου (πρόβλεψη vs πραγματικό):")
    print(A.groupby(b).agg(πρόβλεψη=("risk", "mean"), πραγματικό=("drop", "mean"), n=("drop", "size")).round(3).to_string())
    from sklearn.metrics import roc_auc_score
    print("AUC:", round(roc_auc_score(A['drop'], A.risk), 3))
