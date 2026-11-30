"""Στρατηγικές χαρτοφυλακίου: μηνιαία επιλογή μετοχών + έλεγχος ρίσκου σε επίπεδο χαρτοφυλακίου."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
D = load_all(); SPLIT = pd.Timestamp("2014-01-01")
STOCKS = [k for k in D if k not in ("SPY_L", "IWM_L", "EEM_L", "USO_L", "BNO_L", "SPX")]
C = pd.DataFrame({k: D[k].Close for k in STOCKS}).sort_index(); C = C[C.index >= "2000-01-01"]
R = C.pct_change(fill_method=None)
me = set(C.groupby([C.index.year, C.index.month]).tail(1).index)
mkt = D["SPY_L"].Close.reindex(C.index).ffill()

def build(select="all", n_frac=1/3, cost=0.001):
    W = pd.DataFrame(0.0, index=C.index, columns=C.columns); cur = pd.Series(0.0, index=C.columns)
    for i, t in enumerate(C.index):
        if t in me and i > 260:
            avail = C.iloc[i].notna() & C.iloc[i - 252].notna()
            if avail.sum() >= 5:
                if select == "all":
                    pick = avail[avail].index
                else:
                    mom = (C.iloc[i - 21] / C.iloc[i - 252] - 1)[avail]
                    pick = mom.nlargest(max(3, int(round(len(mom) * n_frac)))).index
                cur = pd.Series(0.0, index=C.columns); cur[pick] = 1 / len(pick)
        W.iloc[i] = cur.values
    return W

def run(W, target=None, band=0.10, cost=0.001, mkt_filter=False):
    Wl = W.shift(1).fillna(0)
    gross = (Wl * R.fillna(0)).sum(1)
    turn = W.diff().abs().sum(1).fillna(0) * cost            # κόστος αλλαγής μετοχών
    expo = pd.Series(1.0, index=C.index)
    if target:
        ew = np.sqrt((gross ** 2).ewm(alpha=0.06, adjust=False).mean() * 252)
        raw = (target / ew).clip(0, 1).fillna(0).values; out = np.zeros(len(raw)); c = 0.0
        for i, x in enumerate(raw):
            if abs(x - c) >= band: c = x
            out[i] = c
        expo = pd.Series(out, index=C.index)
    if mkt_filter:
        expo = expo * np.where(mkt > mkt.rolling(200).mean(), 1.0, 0.5)
    e = expo.shift(1).fillna(0)
    net = gross * e - turn * e - e.diff().abs().fillna(0) * cost
    return net[Wl.sum(1) > 0]

def stats(x):
    eq = (1 + x).cumprod(); yrs = len(x) / 252
    return dict(cagr=eq.iloc[-1] ** (1 / yrs) - 1, sharpe=np.sqrt(252) * x.mean() / x.std(),
                mdd=(eq / eq.cummax() - 1).min(), vol=x.std() * np.sqrt(252))

W_all, W_mom = build("all"), build("mom")
cands = {
    "Ίσα βάρη όλες": run(W_all),
    "Ίσα βάρη + στόχευση ρίσκου 15%": run(W_all, 0.15),
    "Ίσα βάρη + στόχευση ρίσκου 20%": run(W_all, 0.20),
    "Ορμή (κορυφαίο 1/3)": run(W_mom),
    "Ορμή + στόχευση ρίσκου 15%": run(W_mom, 0.15),
    "Ορμή + στόχευση ρίσκου 20%": run(W_mom, 0.20),
    "Ορμή + στόχ. 20% + φίλτρο αγοράς": run(W_mom, 0.20, mkt_filter=True),
    "Μέση μεμονωμένη μετοχή (κράτηση)": R.mean(1)[R.notna().sum(1) >= 5] * 0 + np.nan,
}
rows = []
for name, x in cands.items():
    if x.isna().all():
        continue
    for per, m in [("1999–2013", x.index < SPLIT), ("2014–2026", x.index >= SPLIT)]:
        rows.append(dict(στρατηγική=name, περίοδος=per, **stats(x[m].dropna())))
T = pd.DataFrame(rows).pivot(index="στρατηγική", columns="περίοδος")
pd.set_option("display.width", 220)
print(T.round(3).to_string())
# ανθεκτικότητα: ανά διετία, πόσες φορές νικά το Sharpe των ίσων βαρών
print("\nΑνά 2 χρόνια: % περιόδων με Sharpe > ίσα βάρη")
base = cands["Ίσα βάρη όλες"]
for name in ["Ίσα βάρη + στόχευση ρίσκου 20%", "Ορμή (κορυφαίο 1/3)", "Ορμή + στόχευση ρίσκου 20%"]:
    x = cands[name]; wins = []
    for y in range(2001, 2026, 2):
        m = (x.index.year >= y) & (x.index.year < y + 2)
        if m.sum() > 300: wins.append(stats(x[m])["sharpe"] > stats(base[(base.index.year >= y) & (base.index.year < y + 2)])["sharpe"])
    print(f"  {name:<36} {np.mean(wins):.0%} ({sum(wins)}/{len(wins)})")

# --- φίλτρο αγοράς από τις ίδιες τις μετοχές (ίσα βάρη), για χρήση σε κάθε χρηματιστήριο ---
ew_idx = (1 + R.mean(1, skipna=True).fillna(0)).cumprod()
def run_selfmkt(W, target=0.20):
    global mkt
    saved = mkt; mkt = ew_idx
    try: return run(W, target, mkt_filter=True)
    finally: mkt = saved
x = run_selfmkt(W_mom)
print("\nΟρμή + στόχ. 20% + φίλτρο από τις ίδιες τις μετοχές:")
for per, m in [("1999–2013", x.index < SPLIT), ("2014–2026", x.index >= SPLIT)]:
    print(" ", per, {k: round(v, 3) for k, v in stats(x[m]).items()})
