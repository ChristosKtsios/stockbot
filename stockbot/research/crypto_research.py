"""Κρυπτονομίσματα (BTC, ETH): ισχύει η μηχανή ρίσκου; βοηθά ένα μικρό ποσοστό σε χαρτοφυλάκιο;
Δεδομένα: Coin Metrics Community (ημερήσιο κλείσιμο, USD). Εκπαίδευση < 2020, έλεγχος ≥ 2020.
Τα κρύπτο διαπραγματεύονται 7 ημέρες/εβδομάδα → ετησιοποίηση με 365."""
import os, sys, json
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import forecast as F
R = os.getenv("R", os.path.expanduser("~/stockbot_data"))
H, SPLIT = F.HORIZON, pd.Timestamp("2020-01-01")

def load(c, start):
    d = pd.read_csv(f"{R}/realdata/crypto/{c}.csv", usecols=["time", "PriceUSD"], parse_dates=["time"])
    s = d.set_index("time").PriceUSD.dropna(); s = s[s.index >= start]; s.index = s.index.tz_localize(None)
    return s
C = {"BTC": load("btc", "2013-01-01"), "ETH": load("eth", "2016-01-01")}
for k, s in C.items(): print(k, s.index[0].date(), "→", s.index[-1].date(), len(s))

def ewma_daily(s):  # ημερήσια τυπική απόκλιση (EWMA λ=0,94)
    r = s.pct_change(); return np.sqrt((r**2).ewm(alpha=F.EWMA_ALPHA, adjust=False).mean())

out = {}
# ---------------- A. Εύρος 20 ημερών ----------------
print("\nA. Κάλυψη εύρους 20 ημερών (στόχος 68% / 95%)")
Z = {}
for k, s in C.items():
    sd = ewma_daily(s) * np.sqrt(H)
    z = (np.log(s.shift(-H) / s) / sd).iloc[60:].dropna(); Z[k] = z
    for per, zz in (("train", z[z.index < SPLIT]), ("test", z[z.index >= SPLIT])):
        print(f"  {k} {per}: 68%→{(zz.abs() < F.K68).mean():.1%}   95%→{(zz.abs() < F.K95).mean():.1%}")
ztr = pd.concat([z[z.index < SPLIT] for z in Z.values()])
q = [float(ztr.quantile(p)) for p in (0.025, 0.16, 0.84, 0.975)]
print("  ποσοστημόρια κρύπτο (train):", np.round(q, 3))
for k, z in Z.items():
    zt = z[z.index >= SPLIT]
    print(f"  {k} test με ποσοστημόρια κρύπτο: 68%→{((zt > q[1]) & (zt < q[2])).mean():.1%}  95%→{((zt > q[0]) & (zt < q[3])).mean():.1%}")
out["range_q_crypto"] = q

# ---------------- B. Κίνδυνος πτώσης >10% σε 20 ημέρες ----------------
print("\nB. Κίνδυνος πτώσης >10% (μοντέλο μετοχών EWMA vs ειδικό κρύπτο)")
def feats(s):
    vol = ewma_daily(s) * np.sqrt(252)            # ίδια κλίμακα με το μοντέλο μετοχών
    v20 = s.pct_change().rolling(20).std() * np.sqrt(252)
    vr = (v20 / v20.rolling(252, min_periods=60).median()).fillna(1).clip(0.2, 5)
    import theories as TH
    h52 = TH.high_52w(pd.DataFrame({"High": s, "Close": s}))      # ίδια μεταβλητή με την εφαρμογή
    y = (s[::-1].rolling(H).min()[::-1].shift(-1) / s - 1 < -0.10).astype(float)
    X = pd.DataFrame({"lv": np.log(vol), "lvr": np.log(vr), "h52": h52, "y": y}).iloc[260:-H].dropna()
    return X
def auc(p, y):
    r = pd.Series(p).rank().values; n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
XS = {k: feats(s) for k, s in C.items()}
Xtr = pd.concat([X[X.index < SPLIT] for X in XS.values()])
from sklearn.linear_model import LogisticRegression
lr = LogisticRegression(C=1e6).fit(Xtr[["lv", "lvr", "h52"]], Xtr.y)
for k, X in XS.items():
    Xt = X[X.index >= SPLIT]
    zs = F.RISK_COEF["log_vol"] * Xt.lv + F.RISK_COEF["log_volratio"] * Xt.lvr + F.RISK_COEF["high52"] * Xt.h52 + F.RISK_COEF["const"]
    ps = 1 / (1 + np.exp(-zs)); pc = lr.predict_proba(Xt[["lv", "lvr", "h52"]])[:, 1]
    print(f"  {k} test: πραγματικό {Xt.y.mean():.0%} | μετοχών: πρόβλ. {ps.mean():.0%}, AUC {auc(ps.values, Xt.y.values):.2f}"
          f" | κρύπτο: πρόβλ. {pc.mean():.0%}, AUC {auc(pc, Xt.y.values):.2f}")
out["risk_crypto"] = dict(coef=[float(x) for x in lr.coef_[0]], const=float(lr.intercept_[0]))

# ---------------- C. Στρατηγικές ανά νόμισμα ----------------
print("\nC. Στρατηγικές (έκθεση με καθυστέρηση 1 ημέρας, κόστος ανά αλλαγή)")
def st(x):
    eq = (1 + x).cumprod(); y = len(x) / 365
    return dict(cagr=eq.iloc[-1] ** (1 / y) - 1, sharpe=np.sqrt(365) * x.mean() / x.std() if x.std() > 0 else 0,
                mdd=(eq / eq.cummax() - 1).min())
def expo_vt(s, tv, band=0.10):
    raw = (tv / (ewma_daily(s) * np.sqrt(365))).clip(0, 1).fillna(0).values; o = np.zeros(len(raw)); c = 0.
    for i, x in enumerate(raw):
        if abs(x - c) >= band: c = x
        o[i] = c
    return pd.Series(o, index=s.index)
def trend(s, n=200): return (s > s.rolling(n).mean()).astype(float)
def run(s, e, cost):
    r = s.pct_change().fillna(0); e = e.shift(1).fillna(0)
    return (r * e - e.diff().abs().fillna(0) * cost).iloc[260:]
rows = []
for k, s in C.items():
    for cost, cl in ((0.001, "0,1%"), (0.015, "1,5%")):
        S = {"Κράτηση": pd.Series(1.0, index=s.index), "Στόχος ρίσκου 40%": expo_vt(s, 0.40),
             "Στόχος ρίσκου 20%": expo_vt(s, 0.20), "Τάση SMA200": trend(s),
             "Στόχος 40% + τάση": expo_vt(s, 0.40) * trend(s)}
        for name, e in S.items():
            x = run(s, e, cost if name != "Κράτηση" else 0)
            ch = int((e.diff().abs() > 0).iloc[260:].sum() / (len(x) / 365))
            for per, xx in (("train", x[x.index < SPLIT]), ("test", x[x.index >= SPLIT])):
                rows.append(dict(coin=k, cost=cl, strat=name, per=per, changes_y=ch, **st(xx)))
T = pd.DataFrame(rows)
pd.set_option("display.width", 220)
print(T.pivot_table(index=["coin", "cost", "strat"], columns="per", values=["cagr", "sharpe", "mdd"]).round(2))
T.to_csv("crypto_strats.csv", index=False)

# ---------------- D. Μικρό ποσοστό σε χαρτοφυλάκιο μετοχών ----------------
print("\nD. SPY + κρύπτο (τριμηνιαία επαναστάθμιση), 2016-01 → 2021-03 [όσο υπάρχουν δεδομένα SPY]")
from data_lib import load_all
spy = load_all()["SPY_L"].Close
idx = spy.index[(spy.index >= "2016-01-01") & (spy.index <= "2021-03-31")]
def on(s): return s.reindex(idx, method="ffill")
rs = on(spy).pct_change().fillna(0)
cr = 0.5 * on(C["BTC"]).pct_change().fillna(0) + 0.5 * on(C["ETH"]).pct_change().fillna(0)
cs = pd.concat([C["BTC"], C["ETH"]], axis=1).dropna().mean(axis=1)    # απλή σειρά για έκθεση
e_vt = on(expo_vt(C["BTC"], 0.40) * 0.5 + expo_vt(C["ETH"], 0.40) * 0.5).shift(1).fillna(0)
q_end = set(pd.Series(idx, index=idx).groupby([idx.year, idx.quarter]).tail(1))
def blend(w, sleeve):
    v_s, v_c, out = 1 - w, w, []
    for t, a, b in zip(idx, rs, sleeve):
        v_s *= 1 + a; v_c *= 1 + b; out.append(v_s + v_c)
        if t in q_end: tot = v_s + v_c; v_s, v_c = tot * (1 - w), tot * w
    v = pd.Series(out, index=idx); return v.pct_change().fillna(0)
def st252(x):
    eq = (1 + x).cumprod(); y = len(x) / 252
    return f"Απόδοση/έτος {eq.iloc[-1]**(1/y)-1:6.1%}  Sharpe {np.sqrt(252)*x.mean()/x.std():.2f}  Μέγ.πτώση {(eq/eq.cummax()-1).min():6.1%}"
for name, x in {"100% SPY": rs, "95% SPY + 5% κρύπτο": blend(0.05, cr), "90% SPY + 10% κρύπτο": blend(0.10, cr),
                "90% SPY + 10% κρύπτο με στόχο ρίσκου": blend(0.10, cr * e_vt),
                "100% κρύπτο (50/50 BTC/ETH)": cr}.items():
    print(f"  {name:40s} {st252(x)}")

json.dump(out, open("crypto_params.json", "w"), indent=1)

print("\nE. Από την κορυφή του Νοεμβρίου 2021 έως 05/2026 (δύσκολη περίοδος), κόστος 0,1%")
for k, s in C.items():
    for name, e in {"Κράτηση": pd.Series(1.0, index=s.index), "Στόχος 40% + τάση": expo_vt(s, 0.40) * trend(s)}.items():
        x = run(s, e, 0.001 if name != "Κράτηση" else 0); x = x[x.index >= "2021-11-10"]
        r = st(x); print(f"  {k} {name:20s} απόδοση/έτος {r['cagr']:6.1%}  Sharpe {r['sharpe']:.2f}  μέγ.πτώση {r['mdd']:6.1%}")
