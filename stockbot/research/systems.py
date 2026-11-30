import sys; sys.path.insert(0,'..')
import numpy as np, pandas as pd, theories as T, analysis as A, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all
SPLIT = pd.Timestamp("2014-01-01")
D = load_all()

def run(d, expo):
    """expo: έκθεση 0..1 αποφασισμένη στο κλείσιμο t, εφαρμόζεται στην απόδοση t+1."""
    r = d.Close.pct_change().fillna(0)
    e = expo.shift(1).fillna(0).clip(0, 1)
    net = r * e - e.diff().abs().fillna(0) * 0.001
    return net, r

def systems(d):
    c = d.Close; out = {}
    s200 = c.rolling(200).mean()
    out["Αγορά & κράτηση"] = pd.Series(1.0, index=d.index)
    out["Faber SMA200"] = (c > s200).astype(float)
    # Turtle: είσοδος σε υψηλό 55, έξοδος σε χαμηλό 20
    out["Turtle (Donchian)"] = (T.donchian_breakout(d) > 0).astype(float)
    # Connors RSI(2) – αγορά σε βουτιά σε ανοδική τάση, έξοδος πάνω από SMA5
    r2 = T.rsi(c, 2); s5 = c.rolling(5).mean(); pos = np.zeros(len(d)); p = 0
    for i in range(len(d)):
        if p == 0 and c.iloc[i] > s200.iloc[i] and r2.iloc[i] < 10: p = 1
        elif p == 1 and c.iloc[i] > s5.iloc[i]: p = 0
        pos[i] = p
    out["Connors RSI(2)"] = pd.Series(pos, index=d.index)
    out["Ορμή 12-1 (TSMOM)"] = (T.ts_momentum(d) > 0).astype(float)
    ew = np.sqrt((c.pct_change() ** 2).ewm(alpha=0.06, adjust=False).mean() * 252)
    vt = (0.20 / ew).clip(0, 1)
    out["Στόχευση μεταβλητότητας 20%"] = vt
    out["Στόχ. μεταβλ. + SMA200"] = vt * (c > s200)
    # τρέχον bot (8 θεωρίες, ρυθμίσεις walk-forward)
    df = A.add_indicators(d); sc = A.score_history_fast(df, start=0)
    pos = np.zeros(len(d)); p = 0
    for i, (s, ok) in enumerate(zip(sc.values, (df.Close > df.SMA200).values)):
        if p == 0 and s >= 2 and ok: p = 1
        elif p == 1 and s <= -4: p = 0
        pos[i] = p
    out["Bot (8 θεωρίες)"] = pd.Series(pos, index=d.index)
    return out

def metr(net):
    if len(net) < 250: return None
    yrs = len(net) / 252; eq = (1 + net).cumprod()
    return dict(cagr=eq.iloc[-1] ** (1 / yrs) - 1, sharpe=np.sqrt(252) * net.mean() / net.std() if net.std() > 0 else 0,
                mdd=(eq / eq.cummax() - 1).min(), vol=net.std() * np.sqrt(252))

if __name__ == "__main__":
    rows = []
    for k, d in D.items():
        for name, ex in systems(d).items():
            net, _ = run(d, ex)
            net = net.iloc[300:]; e = ex.iloc[300:]
            for per, m in [("train", net.index < SPLIT), ("test", net.index >= SPLIT)]:
                x = metr(net[m])
                if x: rows.append(dict(series=k, system=name, period=per, expo=e[m].mean(), **x))
    R = pd.DataFrame(rows); R.to_csv("systems_eval.csv", index=False)
    S = R.groupby(["system", "period"])[["cagr", "sharpe", "mdd", "vol", "expo"]].mean().unstack("period")
    order = S[("sharpe", "test")].sort_values(ascending=False).index
    pd.set_option("display.width", 220)
    print(S.loc[order].round(3).to_string())
    # σε πόσες σειρές το Sharpe ξεπέρασε την αγορά & κράτηση (test)
    B = R[R.system == "Αγορά & κράτηση"].set_index(["series", "period"]).sharpe
    R["beats"] = R.apply(lambda r: r.sharpe > B.get((r.series, r.period), np.nan), axis=1)
    print("\nΠοσοστό σειρών με Sharpe > αγορά&κράτηση:")
    print(R[R.system != "Αγορά & κράτηση"].groupby(["system", "period"]).beats.mean().unstack().round(2).loc[[o for o in order if o != "Αγορά & κράτηση"]])
