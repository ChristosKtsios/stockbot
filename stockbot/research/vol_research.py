"""Σύγκριση μοντέλων πρόβλεψης μεταβλητότητας 20 ημερών."""
import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
SPLIT = pd.Timestamp("2014-01-01"); H = 20
D = load_all()

def estimators(d):
    o, h, l, c = (np.log(d[x]) for x in ("Open", "High", "Low", "Close"))
    r = c.diff()
    ok = (d.High > d.Low)                                   # ημέρες με πραγματικό εύρος
    park = ((h - l) ** 2 / (4 * np.log(2))).where(ok)
    gk = (0.5 * (h - l) ** 2 - (2 * np.log(2) - 1) * (c - o) ** 2).where(ok)
    rs = ((h - c) * (h - o) + (l - c) * (l - o)).where(ok)
    on = (o - c.shift())                                    # overnight
    oc = (c - o)
    return r, park, gk, rs, on, oc, ok

def features(d):
    r, park, gk, rs, on, oc, ok = estimators(d)
    F = pd.DataFrame(index=d.index)
    F["r2"] = r ** 2
    F["ewma"] = (r ** 2).ewm(alpha=0.06, adjust=False).mean()          # RiskMetrics
    for name, x in [("park", park), ("gk", gk), ("rs", rs)]:
        F[f"{name}_ew"] = x.fillna(r ** 2).ewm(alpha=0.06, adjust=False).mean()
    n = 20; k = 0.34 / (1.34 + (n + 1) / (n - 1))
    yz = on.rolling(n).var() + k * oc.rolling(n).var() + (1 - k) * rs.fillna(r ** 2).rolling(n).mean()
    F["yz20"] = yz
    # HAR components (σε διακύμανση ημέρας) με βάση RS όπου υπάρχει, αλλιώς r²
    base = (rs.fillna(0) + on ** 2).where(ok, r ** 2)                 # ημερήσια διακύμανση με overnight
    F["har_d"] = base
    F["har_w"] = base.rolling(5).mean()
    F["har_m"] = base.rolling(22).mean()
    F["har_q"] = base.rolling(66).mean()
    F["r2_m"] = (r ** 2).rolling(22).mean()
    F["target"] = (r ** 2)[::-1].rolling(H).mean()[::-1].shift(-1)  # μελλοντική μέση διακύμανση 20 ημερών (close-close)
    F["fwd"] = np.log(d.Close.shift(-H) / d.Close)
    F["fmdd"] = d.Close[::-1].rolling(H).min()[::-1].shift(-1) / d.Close - 1
    F["ok_share"] = ok.rolling(66).mean()
    F["series"] = d.name if hasattr(d, "name") else ""
    return F

rows = []
for k, d in D.items():
    F = features(d); F["series"] = k
    rows.append(F.iloc[300:])
P = pd.concat(rows).replace([np.inf, -np.inf], np.nan)
P = P[P.ok_share > 0.9]                                     # μόνο σειρές με αξιόπιστα OHLC
P["period"] = np.where(P.index < SPLIT, "train", "test")
P = P.dropna(subset=["target", "ewma", "yz20", "har_q", "fwd"])
print("γραμμές:", P.groupby("period").size().to_dict(), "σειρές:", P.series.nunique())

# HAR σε λογαρίθμους, εκπαίδευση στο train
from sklearn.linear_model import LinearRegression
X = lambda Q: np.log(Q[["har_d", "har_w", "har_m", "har_q"]].clip(lower=1e-10))
tr, te = P[P.period == "train"], P[P.period == "test"]
har = LinearRegression().fit(X(tr), np.log(tr.target.clip(lower=1e-10)))
resid = np.log(tr.target.clip(lower=1e-10)) - har.predict(X(tr))
adj = np.log(np.mean(np.exp(resid)))                       # διόρθωση μεροληψίας log
P["har"] = np.exp(har.predict(X(P)) + adj)
print("HAR συντελεστές:", har.coef_.round(3), round(har.intercept_, 3), "adj", round(adj, 3))

# απλός συνδυασμός: HAR + EWMA
lin = LinearRegression(positive=True).fit(np.c_[tr.ewma, P.loc[tr.index].har if False else P[P.period=='train'].har, tr.yz20], tr.target)
P["combo"] = lin.predict(np.c_[P.ewma, P.har, P.yz20])
print("combo βάρη (ewma, har, yz):", lin.coef_.round(3), round(lin.intercept_, 8))

MODELS = ["ewma", "park_ew", "gk_ew", "rs_ew", "yz20", "r2_m", "har", "combo"]
def qlike(f, y): f = f.clip(lower=1e-10); return np.mean(y / f - np.log(y.clip(lower=1e-12) / f) - 1)
def scale_cov(Q, m):
    s = np.sqrt(Q[m].clip(lower=1e-10) * H); z = Q.fwd.abs() / s
    return z
res = []
for per in ["train", "test"]:
    Q = P[P.period == per]
    for m in MODELS:
        logmse = np.mean((np.log(Q[m].clip(lower=1e-10)) - np.log(Q.target.clip(lower=1e-10))) ** 2)
        res.append(dict(model=m, period=per, QLIKE=qlike(Q[m], Q.target), logMSE=logmse,
                        corr=np.corrcoef(np.log(Q[m].clip(lower=1e-10)), np.log(Q.target.clip(lower=1e-10)))[0, 1]))
R = pd.DataFrame(res).pivot(index="model", columns="period")
print(R.round(4).sort_values(("QLIKE", "test")).to_string())
P.to_pickle("vol_panel.pkl")
import pickle; pickle.dump(dict(har=har, adj=adj, combo=lin), open("vol_models.pkl", "wb"))
