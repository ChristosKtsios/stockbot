"""Έλεγχος: ορμή vs χαμηλή μεταβλητότητα vs συνδυασμός, και μίγμα πυρήνας ETF + δορυφόρος.
Χρησιμοποιεί ΜΟΝΟ τιμές (χωρίς look-ahead): τα θεμελιώδη (value/quality) δεν υπάρχουν
point-in-time δωρεάν, άρα δεν ελέγχονται σωστά εδώ."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
D = load_all()
STOCKS = [k for k in D if k not in ("SPY_L","IWM_L","EEM_L","USO_L","BNO_L","SPX")]
C = pd.DataFrame({k: D[k].Close for k in STOCKS}).sort_index(); C = C[C.index >= "2000-01-01"]
R = C.pct_change(fill_method=None)
SPY = D["SPY_L"].Close.reindex(C.index).ffill(); RS = SPY.pct_change().fillna(0)
qe = set(C.groupby([C.index.year, (C.index.month-1)//3]).tail(1).index)   # τρίμηνο
me = set(C.groupby([C.index.year, C.index.month]).tail(1).index)
print("μετοχές:", len(STOCKS), C.index[0].date(), "→", C.index[-1].date())

def build(score, n=3, dates=qe):
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns); cur = pd.Series(0.0, index=C.columns)
    for i, t in enumerate(C.index):
        if t in dates and i > 260:
            ok = C.iloc[i].notna() & C.iloc[i-252].notna()
            if ok.sum() >= 5:
                s = score(i)[ok].dropna(); pick = s.nlargest(n).index
                cur = pd.Series(0.0, index=C.columns); cur[pick] = 1/len(pick)
        W.iloc[i] = cur.values
    return W
mom = lambda i: C.iloc[i-21]/C.iloc[i-252]-1
vol = lambda i: R.iloc[i-252:i].std()
lowv = lambda i: -vol(i)
def combo(i):
    m, v = mom(i).rank(pct=True), (-vol(i)).rank(pct=True); return m + v
def mom_adj(i): return mom(i)/vol(i)       # ορμή ανά μονάδα ρίσκου

def run(W, cost=0.001, target=0.20, filt=True, band=0.10):
    Wl = W.shift(1).fillna(0); g = (Wl*R.fillna(0)).sum(1)
    turn = W.diff().abs().sum(1).fillna(0)*cost
    ew = np.sqrt((g**2).ewm(alpha=0.06, adjust=False).mean()*252)
    raw = (target/ew).clip(0,1).fillna(0).values; out=np.zeros(len(raw)); c=0.
    for i,x in enumerate(raw):
        if abs(x-c)>=band: c=x
        out[i]=c
    e = pd.Series(out, index=C.index)
    if filt:
        ewi = (1+R.mean(1).fillna(0)).cumprod()
        e = e*np.where(ewi > ewi.rolling(200).mean(), 1., .5)
    e = e.shift(1).fillna(0)
    net = g*e - turn*e - e.diff().abs().fillna(0)*cost
    return net[Wl.sum(1)>0]

def st(x):
    eq=(1+x).cumprod(); y=len(x)/252
    return dict(CAGR=eq.iloc[-1]**(1/y)-1, Sharpe=np.sqrt(252)*x.mean()/x.std(),
                MDD=(eq/eq.cummax()-1).min())
rows={}
strats = {"Ορμή 3/τρίμ.": build(mom), "Χαμ. μεταβλ. 3/τρίμ.": build(lowv),
          "Ορμή+Χαμ.μεταβλ. 3/τρίμ.": build(combo), "Ορμή/ρίσκο 3/τρίμ.": build(mom_adj),
          "Ορμή 5/μήνα": build(mom, 5, me), "Ορμή+Χαμ.μεταβλ. 5/μήνα": build(combo, 5, me)}
nets = {k: run(W) for k, W in strats.items()}
nets["SPY κράτηση"] = RS[nets["Ορμή 3/τρίμ."].index]
for core in (0.7, 0.5):
    for k in ("Ορμή 3/τρίμ.", "Ορμή+Χαμ.μεταβλ. 3/τρίμ."):
        idx = nets[k].index
        nets[f"{int(core*100)}% ETF + {int((1-core)*100)}% {k}"] = core*RS[idx] + (1-core)*nets[k]
out=[]
for k,x in nets.items():
    for per,(a,b) in {"Train<2014":("2000","2013-12-31"),"Test 2014+":("2014","2100"),"Test 2020+":("2020","2100")}.items():
        s=st(x[a:b]); out.append(dict(strategy=k, period=per, **s))
df=pd.DataFrame(out).pivot(index="strategy", columns="period")
pd.set_option("display.width",250); pd.set_option("display.float_format", lambda v:f"{v:.2f}")
print(df.round(3))
df.to_csv("factor_combo.csv")

# --- Δίκαιη σύγκριση μόνο όπου υπάρχει SPY (έως 31/3/2021) ---
print("\nΈλεγχος 2014-01 → 2021-03 (υπάρχει SPY):")
end = "2021-03-31"
for k,x in nets.items():
    s = st(x["2014":end]); print(f"{k:42s} CAGR {s['CAGR']:6.1%}  Sharpe {s['Sharpe']:.2f}  MDD {s['MDD']:6.1%}")
