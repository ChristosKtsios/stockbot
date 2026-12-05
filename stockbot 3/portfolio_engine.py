"""
Προτεινόμενο χαρτοφυλάκιο (επιλογή από έλεγχο, όχι υπόθεση)
===========================================================
Κανόνες επιλεγμένοι στα δεδομένα 1999–2013 και επιβεβαιωμένοι στα 2014–2026
(research/portfolio_research.py, ~19 μετοχές, κόστος 0,1% ανά κίνηση):

  1. Κάθε τέλος μήνα: οι μετοχές του καλύτερου 1/3 σε ορμή 12-1, ίσα βάρη.
  2. Συνολική έκθεση σε μετοχές: στόχευση μεταβλητότητας ΧΑΡΤΟΦΥΛΑΚΙΟΥ (π.χ. 20%), με περιθώριο 10 μονάδων.
  3. Φίλτρο αγοράς: μισή έκθεση όταν ο δείκτης ίσων βαρών των ίδιων μετοχών είναι κάτω από τον SMA200.

                         Sharpe 1999–2013 / 2014–2026     Μέγ. πτώση      Απόδοση/έτος
  Ίσα βάρη (κράτηση)          0,65 / 0,99                −55% / −43%     15,4% / 22,8%
  Αυτή η στρατηγική           0,95 / 1,06                −27% / −25%     15,9% / 19,1%
"""
import numpy as np
import pandas as pd

BAND = 0.10
TOP_FRAC = 1 / 3
MIN_PICKS = 3


def _closes(data: dict) -> pd.DataFrame:
    C = pd.DataFrame({t: d["Close"] for t, d in data.items()}).sort_index()
    return C.ffill(limit=5)


def momentum(C: pd.DataFrame, i: int) -> pd.Series:
    if i < 252:
        return pd.Series(dtype=float)
    m = C.iloc[i - 21] / C.iloc[i - 252] - 1
    return m[C.iloc[i].notna() & C.iloc[i - 252].notna()].dropna()


def picks_at(C: pd.DataFrame, i: int, n_picks: int | None = None) -> list:
    m = momentum(C, i)
    k = n_picks or max(MIN_PICKS, int(round(len(m) * TOP_FRAC)))
    if len(m) < max(MIN_PICKS, k):
        return []
    return list(m.nlargest(k).index)


def simulate(data: dict, target_vol: float = 0.20, cost: float = 0.001, market_filter: bool = True,
             n_picks: int | None = None, freq: str = "M", expo_daily: bool = True) -> dict:
    """freq: "M" μηνιαία / "Q" ανά τρίμηνο. expo_daily=False: η έκθεση αλλάζει μόνο στις αναδιαρθρώσεις
    (λιγότερες συναλλαγές – για λογαριασμούς με λίγες δωρεάν συναλλαγές)."""
    C = _closes(data)
    R = C.pct_change(fill_method=None)
    step = 3 if freq == "Q" else 1
    month_end = set(C.groupby([C.index.year, (C.index.month - 1) // step]).tail(1).index)
    W = np.zeros(C.shape)
    cur = np.zeros(C.shape[1])
    cols = list(C.columns)
    for i, t in enumerate(C.index):
        if t in month_end:
            p = picks_at(C, i, n_picks)
            if p:
                cur = np.zeros(C.shape[1])
                cur[[cols.index(x) for x in p]] = 1 / len(p)
        W[i] = cur
    W = pd.DataFrame(W, index=C.index, columns=cols)
    Wl = W.shift(1).fillna(0)
    gross = (Wl * R.fillna(0)).sum(1)
    turnover = W.diff().abs().sum(1).fillna(0)
    ew = np.sqrt((gross ** 2).ewm(alpha=0.06, adjust=False).mean() * 252)
    raw = (target_vol / ew).clip(0, 1).fillna(0).to_numpy()
    out, c = np.zeros(len(raw)), 0.0
    for i, x in enumerate(raw):
        if abs(x - c) >= BAND:
            c = x
        out[i] = c
    expo = pd.Series(out, index=C.index)
    idx = (1 + R.mean(1, skipna=True).fillna(0)).cumprod()
    mkt_ok = idx > idx.rolling(200, min_periods=150).mean()
    if market_filter:
        expo = expo * np.where(mkt_ok, 1.0, 0.5)
    if not expo_daily:                                  # κρατά την έκθεση σταθερή μεταξύ αναδιαρθρώσεων
        mask = pd.Series(C.index.isin(list(month_end)), index=C.index)
        expo = expo.where(mask).ffill().fillna(0)
    e = expo.shift(1).fillna(0)
    net = gross * e - turnover * e * cost - e.diff().abs().fillna(0) * cost
    active = Wl.sum(1) > 0
    net, bench = net[active], R.mean(1, skipna=True).fillna(0)[active]
    # συναλλαγές: κάθε θέση που αλλάζει μέγεθος (μπαίνει, βγαίνει ή αλλάζει λόγω έκθεσης)
    pos = W.mul(expo, axis=0)
    trades = int(((pos.diff().abs() > 1e-9).sum(axis=1))[active].sum())
    years = max(active.sum() / 252, 1e-9)
    return dict(weights=W, exposure=expo, net=net, bench=bench, market_ok=mkt_ok, closes=C,
                trades_per_year=trades / years)


def stats(x: pd.Series) -> dict:
    x = x.dropna()
    if len(x) < 60:
        return {}
    eq = (1 + x).cumprod()
    yrs = len(x) / 252
    return dict(cagr=float(eq.iloc[-1] ** (1 / yrs) - 1), sharpe=float(np.sqrt(252) * x.mean() / x.std()) if x.std() > 0 else 0.0,
                max_dd=float((eq / eq.cummax() - 1).min()), vol=float(x.std() * np.sqrt(252)), years=yrs)


def current_portfolio(data: dict, capital: float, target_vol: float = 0.20, prices_eur: dict | None = None,
                      n_picks: int | None = None, freq: str = "M", expo_daily: bool = True) -> dict:
    """Σημερινή πρόταση: ποιες μετοχές, πόσα € η καθεμία, πόσα μετρητά."""
    sim = simulate(data, target_vol, n_picks=n_picks, freq=freq, expo_daily=expo_daily)
    C = sim["closes"]
    i = len(C) - 1
    picks = picks_at(C, i, n_picks)
    expo = float(sim["exposure"].iloc[-1])
    invest = capital * expo
    m = momentum(C, i)
    rows = []
    for t in picks:
        amt = invest / len(picks)
        px = (prices_eur or {}).get(t)
        rows.append(dict(ticker=t, weight=expo / len(picks), amount=amt, momentum=float(m.get(t, np.nan)),
                         shares=(amt / px) if px else None, price_eur=px))
    held = sim["weights"].iloc[-1]
    held_now = [t for t in held.index if held[t] > 0]
    return dict(picks=rows, exposure=expo, cash=capital - invest, market_ok=bool(sim["market_ok"].iloc[-1]),
                held_since_last_rebalance=held_now, sim=sim,
                next_rebalance=str((C.index[-1] + pd.offsets.BMonthEnd(0 if C.index[-1] != C.index[-1] + pd.offsets.BMonthEnd(0) else 1)).date()),
                n_universe=int(len(m)))
