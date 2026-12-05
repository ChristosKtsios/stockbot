"""
Βιβλιοθήκη θεωριών τεχνικής ανάλυσης
====================================
Κάθε θεωρία είναι μια συνάρτηση που παίρνει ημερήσια OHLCV και επιστρέφει
για ΚΑΘΕ ημέρα ένα σκορ στο [-2, +2] (θετικό = ανοδικό), χρησιμοποιώντας
ΜΟΝΟ δεδομένα μέχρι εκείνη την ημέρα (χωρίς «κλέψιμο» από το μέλλον).

Οι θεωρίες χωρίζονται σε οικογένειες:
  Τάση · Ορμή/Ταλαντωτές · Όγκος · Μεταβλητότητα · Μοτίβα · Εποχικότητα

Όπου υπάρχει, δίνεται η πρωτότυπη πηγή.
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd


# =====================================================================
#  Βοηθητικά
# =====================================================================
def sma(s, n): return s.rolling(n).mean()
def ema(s, n): return s.ewm(span=n, adjust=False).mean()
def wilder(s, n): return s.ewm(alpha=1 / n, adjust=False).mean()


def true_range(d):
    pc = d.Close.shift()
    return pd.concat([d.High - d.Low, (d.High - pc).abs(), (d.Low - pc).abs()], axis=1).max(axis=1)


def atr(d, n=14): return wilder(true_range(d), n)


def rsi(c, n=14):
    x = c.diff()
    rs = wilder(x.clip(lower=0), n) / wilder(-x.clip(upper=0), n).replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def clip2(x): return pd.Series(np.clip(np.asarray(x, float), -2, 2), index=x.index)


def sgn(cond_pos, cond_neg, idx, pos=1, neg=-1):
    return pd.Series(np.select([cond_pos, cond_neg], [pos, neg], 0), index=idx, dtype=float)


def crossed_up(a, b):
    return (a > b) & (a.shift() <= b.shift())


def crossed_down(a, b):
    return (a < b) & (a.shift() >= b.shift())


def recent(cond, n):
    """Το γεγονός συνέβη μέσα στις τελευταίες n ημέρες."""
    return cond.astype(float).rolling(n, min_periods=1).max().astype(bool)


# =====================================================================
#  ΤΑΣΗ
# =====================================================================
def dow_theory(d):
    """Dow / Hamilton / Rhea (1932): υψηλότερες κορυφές & πάτοι, επιβεβαίωση από όγκο."""
    k, n = 5, len(d)
    h, l, c, v = (d[x].to_numpy(float) for x in ("High", "Low", "Close", "Volume"))
    hmax = d.High.rolling(2 * k + 1, center=True).max().to_numpy()
    lmin = d.Low.rolling(2 * k + 1, center=True).min().to_numpy()
    pk, tr = np.flatnonzero(h == hmax), np.flatnonzero(l == lmin)
    up = np.r_[False, np.diff(c) > 0]
    dn = np.r_[False, np.diff(c) < 0]
    out = np.zeros(n)
    for i in range(n):
        lo, hi = i - 144, i - k
        p = pk[(pk >= lo) & (pk <= hi)][-2:]
        t = tr[(tr >= lo) & (tr <= hi)][-2:]
        if len(p) < 2 or len(t) < 2:
            continue
        w = slice(max(i - 18, 0), i + 1)
        uv = v[w][up[w]].mean() if up[w].any() else np.nan
        dv = v[w][dn[w]].mean() if dn[w].any() else np.nan
        if h[p[1]] > h[p[0]] and l[t[1]] > l[t[0]]:
            out[i] = 2 if uv > dv else 1
        elif h[p[1]] < h[p[0]] and l[t[1]] < l[t[0]]:
            out[i] = -2 if dv > uv else -1
    return pd.Series(out, index=d.index)


def golden_cross(d):
    """Granville: SMA50 vs SMA200 (Golden / Death Cross)."""
    s50, s200 = sma(d.Close, 50), sma(d.Close, 200)
    cross = recent(np.sign(s50 - s200).diff().fillna(0) != 0, 10)
    bull = (s50 > s200) & (d.Close > s200)
    bear = (s50 < s200) & (d.Close < s200)
    out = sgn(bull, bear, d.index) * np.where(cross, 2, 1)
    return out.where(s200.notna(), 0)


def sma200_filter(d):
    """Faber (2007) / Siegel: τιμή πάνω ή κάτω από τον κινητό μέσο 200 ημερών."""
    s = sma(d.Close, 200)
    dist = d.Close / s - 1
    return pd.Series(np.select([dist > 0.05, dist > 0, dist < -0.05, dist <= 0], [2, 1, -2, -1], 0),
                     index=d.index, dtype=float).where(s.notna(), 0)


def adx_dmi(d):
    """Wilder (1978): ADX = ισχύς τάσης, +DI/−DI = κατεύθυνση."""
    up, dn = d.High.diff(), -d.Low.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    a = atr(d)
    pdi, mdi = 100 * wilder(pdm, 14) / a, 100 * wilder(mdm, 14) / a
    adx = wilder(100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan), 14)
    mag = np.where(adx >= 25, 2, np.where(adx >= 20, 1, 0))
    return pd.Series(np.where(pdi > mdi, mag, -mag), index=d.index, dtype=float)


def ichimoku(d):
    """Hosoda (1969): τιμή vs σύννεφο (Kumo) και Tenkan/Kijun."""
    mid = lambda n: (d.High.rolling(n).max() + d.Low.rolling(n).min()) / 2
    tk, kj = mid(9), mid(26)
    a, b = ((tk + kj) / 2).shift(26), mid(52).shift(26)
    top, bot = np.maximum(a, b), np.minimum(a, b)
    bull_tk = tk > kj
    out = np.where(d.Close > top, np.where(bull_tk, 2, 1), np.where(d.Close < bot, np.where(~bull_tk, -2, -1), 0))
    return pd.Series(out, index=d.index, dtype=float).where(b.notna(), 0)


def macd(d):
    """Appel (1979): MACD(12,26,9) διασταύρωση με τη γραμμή σήματος."""
    m = ema(d.Close, 12) - ema(d.Close, 26)
    s = ema(m, 9)
    above = m > s
    fresh = recent(above.astype(int).diff().fillna(0) != 0, 3)
    return pd.Series(np.where(above, 1, -1) * np.where(fresh, 2, 1), index=d.index, dtype=float)


def parabolic_sar(d, step=0.02, mx=0.2):
    """Wilder (1978): Parabolic Stop and Reverse."""
    h, l = d.High.to_numpy(float), d.Low.to_numpy(float)
    n = len(d)
    trend = np.ones(n)
    if n < 3:
        return pd.Series(0.0, index=d.index)
    up, sar, ep, af = True, l[0], h[0], step
    for i in range(1, n):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, l[i - 1], l[i - 2] if i > 1 else l[i - 1])
            if l[i] < sar:
                up, sar, ep, af = False, ep, l[i], step
            elif h[i] > ep:
                ep, af = h[i], min(af + step, mx)
        else:
            sar = max(sar, h[i - 1], h[i - 2] if i > 1 else h[i - 1])
            if h[i] > sar:
                up, sar, ep, af = True, ep, h[i], step
            elif l[i] < ep:
                ep, af = l[i], min(af + step, mx)
        trend[i] = 1 if up else -1
    t = pd.Series(trend, index=d.index)
    flip = recent(t.diff().fillna(0) != 0, 3)
    return t * np.where(flip, 2, 1)


def donchian_breakout(d):
    """Donchian / Turtle Traders (Dennis & Eckhardt): σπάσιμο υψηλού 55 ημερών, έξοδος στο χαμηλό 20."""
    hi55, lo55 = d.High.rolling(55).max().shift(), d.Low.rolling(55).min().shift()
    hi20, lo20 = d.High.rolling(20).max().shift(), d.Low.rolling(20).min().shift()
    state = np.zeros(len(d))
    s = 0
    for i, (c, a, b, x, y) in enumerate(zip(d.Close, hi55, lo55, hi20, lo20)):
        if np.isnan(a):
            continue
        if c > a:
            s = 2
        elif c < b:
            s = -2
        elif s > 0 and c < y:
            s = 0
        elif s < 0 and c > x:
            s = 0
        state[i] = s
    return pd.Series(state, index=d.index)


def supertrend(d, n=10, mult=3.0):
    """Supertrend (O. Seban): ζώνη ATR που ακολουθεί την τάση."""
    a = atr(d, n).to_numpy()
    hl2 = ((d.High + d.Low) / 2).to_numpy()
    c = d.Close.to_numpy()
    ub, lb = hl2 + mult * a, hl2 - mult * a
    fu, fl, tr = ub.copy(), lb.copy(), np.ones(len(d))
    for i in range(1, len(d)):
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        tr[i] = 1 if c[i] > fu[i - 1] else -1 if c[i] < fl[i - 1] else tr[i - 1]
    return pd.Series(tr, index=d.index)


def aroon(d, n=25):
    """Chande (1995): Aroon Up/Down – πόσο πρόσφατο είναι το υψηλό/χαμηλό."""
    up = d.High.rolling(n + 1).apply(lambda x: x.argmax(), raw=True) / n * 100
    dn = d.Low.rolling(n + 1).apply(lambda x: x.argmin(), raw=True) / n * 100
    osc = up - dn
    return pd.Series(np.select([osc > 50, osc > 0, osc < -50, osc < 0], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def trix(d, n=15):
    """Hutson (1980): TRIX – ρυθμός μεταβολής τριπλού EMA."""
    t = ema(ema(ema(d.Close, n), n), n).pct_change() * 100
    sig = ema(t, 9)
    return sgn(t > sig, t < sig, d.index) + sgn(t > 0, t < 0, d.index)


def vortex(d, n=14):
    """Botes & Siepman (2010): Vortex Indicator VI+ / VI−."""
    tr = true_range(d).rolling(n).sum()
    vp = (d.High - d.Low.shift()).abs().rolling(n).sum() / tr
    vm = (d.Low - d.High.shift()).abs().rolling(n).sum() / tr
    diff = vp - vm
    return pd.Series(np.select([diff > 0.1, diff > 0, diff < -0.1, diff < 0], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def kst(d):
    """Pring: Know Sure Thing – σταθμισμένη ορμή τεσσάρων διαστημάτων."""
    roc = lambda n: d.Close.pct_change(n) * 100
    k = sma(roc(10), 10) + 2 * sma(roc(15), 10) + 3 * sma(roc(20), 10) + 4 * sma(roc(30), 15)
    s = sma(k, 9)
    return sgn(k > s, k < s, d.index) + sgn(k > 0, k < 0, d.index)


def ts_momentum(d):
    """Moskowitz, Ooi & Pedersen (2012): απόδοση 12 μηνών χωρίς τον τελευταίο μήνα."""
    r = d.Close.shift(21) / d.Close.shift(252) - 1
    return pd.Series(np.select([r > 0.2, r > 0, r < -0.2, r <= 0], [2, 1, -2, -1], 0), index=d.index,
                     dtype=float).where(r.notna(), 0)


def high_52w(d):
    """George & Hwang (2004): απόσταση από το υψηλό 52 εβδομάδων."""
    hi = d.High.rolling(252).max()
    x = d.Close / hi
    return pd.Series(np.select([x > 0.95, x > 0.85, x < 0.6, x < 0.75], [2, 1, -2, -1], 0), index=d.index,
                     dtype=float).where(hi.notna() & (d.index >= d.index[min(251, len(d) - 1)]), 0)


def heikin_ashi(d):
    """Ιαπωνική τεχνική Heikin-Ashi: διαδοχικά «καθαρά» κεριά τάσης."""
    hc = (d.Open + d.High + d.Low + d.Close) / 4
    ho = hc.shift().ewm(alpha=0.5, adjust=False).mean()
    bull = (hc > ho).astype(int)
    streak_b = bull.groupby((bull != bull.shift()).cumsum()).cumcount() + 1
    return pd.Series(np.where(bull == 1, np.where(streak_b >= 3, 2, 1), np.where(streak_b >= 3, -2, -1)),
                     index=d.index, dtype=float)


def elder_impulse(d):
    """Elder (2002): Impulse System – κλίση EMA13 + κλίση ιστογράμματος MACD."""
    e = ema(d.Close, 13)
    m = ema(d.Close, 12) - ema(d.Close, 26)
    hist = m - ema(m, 9)
    g = (e.diff() > 0) & (hist.diff() > 0)
    r = (e.diff() < 0) & (hist.diff() < 0)
    return sgn(g, r, d.index)


# =====================================================================
#  ΟΡΜΗ / ΤΑΛΑΝΤΩΤΕΣ
# =====================================================================
def rsi_wilder(d):
    """Wilder (1978): RSI(14) – >70 υπεραγορά, <30 υπερπώληση."""
    r, p = rsi(d.Close), rsi(d.Close).shift()
    return pd.Series(np.select([(p < 30) & (r >= 30), (p > 70) & (r <= 70), r < 30, r > 70], [2, -2, 1, -1], 0),
                     index=d.index, dtype=float)


def connors_rsi2(d):
    """Connors & Alvarez (2009): RSI(2) – αγορά σε βουτιές μέσα σε ανοδική τάση."""
    r = rsi(d.Close, 2)
    up = d.Close > sma(d.Close, 200)
    return pd.Series(np.select([up & (r < 5), up & (r < 10), ~up & (r > 95), ~up & (r > 90)], [2, 1, -2, -1], 0),
                     index=d.index, dtype=float)


def stochastic(d, n=14):
    """Lane (1950s): Stochastic %K/%D."""
    lo, hi = d.Low.rolling(n).min(), d.High.rolling(n).max()
    k = 100 * (d.Close - lo) / (hi - lo).replace(0, np.nan)
    k = sma(k, 3)
    dd = sma(k, 3)
    return pd.Series(np.select([(k < 20) & crossed_up(k, dd), (k > 80) & crossed_down(k, dd), k < 20, k > 80],
                               [2, -2, 1, -1], 0), index=d.index, dtype=float)


def williams_r(d, n=14):
    """Larry Williams (1973): %R."""
    hi, lo = d.High.rolling(n).max(), d.Low.rolling(n).min()
    w = -100 * (hi - d.Close) / (hi - lo).replace(0, np.nan)
    return pd.Series(np.select([w < -95, w < -80, w > -5, w > -20], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def cci(d, n=20):
    """Lambert (1980): Commodity Channel Index."""
    tp = (d.High + d.Low + d.Close) / 3
    md = tp.rolling(n).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    c = (tp - sma(tp, n)) / (0.015 * md)
    return pd.Series(np.select([c < -200, c < -100, c > 200, c > 100], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def ultimate_osc(d):
    """Larry Williams (1976): Ultimate Oscillator (7/14/28)."""
    pc = d.Close.shift()
    bp = d.Close - np.minimum(d.Low, pc)
    tr = np.maximum(d.High, pc) - np.minimum(d.Low, pc)
    avg = lambda n: bp.rolling(n).sum() / tr.rolling(n).sum()
    uo = 100 * (4 * avg(7) + 2 * avg(14) + avg(28)) / 7
    return pd.Series(np.select([uo < 30, uo < 40, uo > 70, uo > 60], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def coppock(d):
    """Coppock (1962): μακροπρόθεσμο σήμα αγοράς όταν η καμπύλη στρίβει πάνω από αρνητικές τιμές."""
    roc = lambda n: d.Close.pct_change(n) * 100
    cc = (roc(294) + roc(231)).rolling(210).apply(lambda x: np.dot(x, np.arange(1, len(x) + 1)) / np.arange(1, len(x) + 1).sum(), raw=True)
    turn_up = (cc < 0) & (cc.diff() > 0) & (cc.diff().shift() <= 0)
    return pd.Series(np.select([recent(turn_up, 20), cc > 0, cc < 0], [2, 1, -1], 0), index=d.index, dtype=float)


def short_term_reversal(d):
    """Jegadeesh (1990), Lehmann (1990): οι χαμένοι του τελευταίου μήνα τείνουν να ανακάμπτουν."""
    r = d.Close.pct_change(21)
    vol = d.Close.pct_change().rolling(63).std() * np.sqrt(21)
    z = r / vol
    return pd.Series(np.select([z < -2, z < -1, z > 2, z > 1], [2, 1, -2, -1], 0), index=d.index, dtype=float)


# =====================================================================
#  ΟΓΚΟΣ
# =====================================================================
def obv(d):
    """Granville (1963): On-Balance Volume – επιβεβαίωση ή απόκλιση από την τιμή."""
    o = (np.sign(d.Close.diff()).fillna(0) * d.Volume).cumsum()
    ou, pu = o > o.shift(20), d.Close > d.Close.shift(20)
    return pd.Series(np.select([ou & pu, ~ou & ~pu, ou & ~pu], [1, -1, 2], -2), index=d.index, dtype=float)


def chaikin_mf(d, n=20):
    """Chaikin: Chaikin Money Flow."""
    mfm = ((d.Close - d.Low) - (d.High - d.Close)) / (d.High - d.Low).replace(0, np.nan)
    cmf = (mfm * d.Volume).rolling(n).sum() / d.Volume.rolling(n).sum()
    return pd.Series(np.select([cmf > 0.2, cmf > 0.05, cmf < -0.2, cmf < -0.05], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def mfi(d, n=14):
    """Quong & Soudack (1989): Money Flow Index – «RSI με όγκο»."""
    tp = (d.High + d.Low + d.Close) / 3
    rmf = tp * d.Volume
    pos = rmf.where(tp > tp.shift(), 0).rolling(n).sum()
    neg = rmf.where(tp < tp.shift(), 0).rolling(n).sum()
    m = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
    return pd.Series(np.select([m < 10, m < 20, m > 90, m > 80], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def force_index(d):
    """Elder (1993): Force Index – τιμή × όγκος."""
    f = ema(d.Close.diff() * d.Volume, 13)
    z = f / f.abs().rolling(100).mean()
    return pd.Series(np.select([z > 1, z > 0, z < -1, z < 0], [2, 1, -2, -1], 0), index=d.index, dtype=float)


def volume_climax(d):
    """Wyckoff (selling/buying climax, απλοποιημένο): ακραίος όγκος σε ακραία κίνηση → αναστροφή."""
    vz = (d.Volume - d.Volume.rolling(50).mean()) / d.Volume.rolling(50).std()
    r = d.Close.pct_change()
    rz = r / r.rolling(50).std()
    sell_climax = recent((vz > 3) & (rz < -2.5), 5)
    buy_climax = recent((vz > 3) & (rz > 2.5) & (d.Close > d.Close.rolling(50).max().shift() * 0.98), 5)
    return sgn(sell_climax, buy_climax, d.index)


# =====================================================================
#  ΜΕΤΑΒΛΗΤΟΤΗΤΑ
# =====================================================================
def bollinger(d):
    """Bollinger: %b – επιστροφή στον μέσο σε πλάγια αγορά (ADX<20)."""
    m, s = sma(d.Close, 20), d.Close.rolling(20).std(ddof=0)
    pb = (d.Close - (m - 2 * s)) / (4 * s)
    ranging = adx_dmi(d).abs() == 0
    return sgn(ranging & (pb < 0), ranging & (pb > 1), d.index)


def keltner_breakout(d):
    """Keltner (1960) / Raschke: κλείσιμο έξω από EMA20 ± 2×ATR."""
    m, a = ema(d.Close, 20), atr(d, 10)
    return sgn(d.Close > m + 2 * a, d.Close < m - 2 * a, d.index, 2, -2) + sgn(d.Close > m, d.Close < m, d.index) * 0


def volatility_regime(d):
    """Moreira & Muir (2017): σε περιόδους υψηλής μεταβλητότητας το ρίσκο/απόδοση χειροτερεύει."""
    v = d.Close.pct_change().rolling(21).std()
    med = v.rolling(756, min_periods=252).median()
    x = v / med
    return pd.Series(np.select([x < 0.75, x < 1.0, x > 2.0, x > 1.4], [1, 0, -2, -1], 0), index=d.index,
                     dtype=float).where(med.notna(), 0)


def bollinger_squeeze(d):
    """Bollinger squeeze: χαμηλή μεταβλητότητα → σπάσιμο προς την κατεύθυνση της εξόδου."""
    m, s = sma(d.Close, 20), d.Close.rolling(20).std(ddof=0)
    w = 4 * s / m
    squeeze = recent(w <= w.rolling(126).min() * 1.1, 10)
    return sgn(squeeze & (d.Close > m + 2 * s), squeeze & (d.Close < m - 2 * s), d.index, 2, -2)


# =====================================================================
#  ΜΟΤΙΒΑ
# =====================================================================
def candlesticks(d):
    """Nison (1991): engulfing, hammer, shooting star (με τάση των 10 προηγούμενων ημερών)."""
    o, h, l, c = d.Open, d.High, d.Low, d.Close
    body = (c - o).abs()
    rng = (h - l).replace(0, np.nan)
    down_before = c.shift() < c.shift(10)
    up_before = c.shift() > c.shift(10)
    bull_eng = (c > o) & (c.shift() < o.shift()) & (c >= o.shift()) & (o <= c.shift()) & down_before
    bear_eng = (c < o) & (c.shift() > o.shift()) & (c <= o.shift()) & (o >= c.shift()) & up_before
    lower = np.minimum(o, c) - l
    upper = h - np.maximum(o, c)
    hammer = (lower > 2 * body) & (upper < body) & (body / rng < 0.35) & down_before
    star = (upper > 2 * body) & (lower < body) & (body / rng < 0.35) & up_before
    return sgn(recent(bull_eng | hammer, 3), recent(bear_eng | star, 3), d.index)


def fibonacci(d):
    """Fibonacci retracement: διόρθωση 38,2%–61,8% μέσα σε ανοδική/καθοδική κίνηση."""
    hi, lo = d.High.rolling(120).max(), d.Low.rolling(120).min()
    hi_pos = d.High.rolling(120).apply(np.argmax, raw=True)
    lo_pos = d.Low.rolling(120).apply(np.argmin, raw=True)
    upmove = lo_pos < hi_pos                       # ο πάτος ήρθε πριν την κορυφή
    rng = hi - lo
    retr_up = (hi - d.Close) / rng                 # διόρθωση από την κορυφή
    retr_dn = (d.Close - lo) / rng
    big = rng / lo > 0.2
    in_zone_up = upmove & big & retr_up.between(0.382, 0.618) & (d.Close > d.Close.shift())
    in_zone_dn = ~upmove & big & retr_dn.between(0.382, 0.618) & (d.Close < d.Close.shift())
    return sgn(in_zone_up, in_zone_dn, d.index)


def support_resistance(d):
    """Στήριξη/αντίσταση: σπάσιμο πρόσφατης ζώνης συσσώρευσης (pivot highs/lows 60 ημερών)."""
    res, sup = d.High.rolling(60).max().shift(), d.Low.rolling(60).min().shift()
    a = atr(d)
    breakout = (d.Close > res) & (d.Close.shift() <= res.shift())
    breakdown = (d.Close < sup) & (d.Close.shift() >= sup.shift())
    near_sup = (d.Close - sup) < 0.5 * a
    near_res = (res - d.Close) < 0.5 * a
    return sgn(recent(breakout, 5), recent(breakdown, 5), d.index, 2, -2) + sgn(near_sup, near_res, d.index) * 0


# =====================================================================
#  ΕΠΟΧΙΚΟΤΗΤΑ
# =====================================================================
def halloween(d):
    """Bouman & Jacobsen (2002): «Sell in May» – Νοέμβριος–Απρίλιος καλύτεροι μήνες."""
    m = d.index.month
    return pd.Series(np.where((m >= 11) | (m <= 4), 1, -1), index=d.index, dtype=float)


def turn_of_month(d):
    """Ariel (1987), Lakonishok & Smidt (1988): τελευταία ημέρα + 3 πρώτες του μήνα."""
    idx = d.index
    s = pd.Series(1, index=idx)
    pos = s.groupby([idx.year, idx.month]).cumcount() + 1
    # την τελευταία ημέρα του μήνα δεν την ξέρουμε μέχρι να περάσει – χρησιμοποιούμε ημερολόγιο
    last_bd = (idx + pd.offsets.BDay(1)).month != idx.month
    return pd.Series(np.where(last_bd | (pos <= 3), 1, 0), index=idx, dtype=float)


# =====================================================================
#  Κατάλογος
# =====================================================================
@dataclass(frozen=True)
class Theory:
    key: str
    name: str
    family: str
    source: str
    fn: Callable


T = Theory
CATALOG = [
    T("dow", "Θεωρία Dow", "Τάση", "Dow, Hamilton, Rhea (1932)", dow_theory),
    T("golden", "Golden/Death Cross", "Τάση", "Granville (1960)", golden_cross),
    T("sma200", "Φίλτρο SMA200", "Τάση", "Faber (2007), Siegel", sma200_filter),
    T("adx", "ADX/DMI", "Τάση", "Wilder (1978)", adx_dmi),
    T("ichimoku", "Ichimoku", "Τάση", "Hosoda (1969)", ichimoku),
    T("macd", "MACD", "Τάση", "Appel (1979)", macd),
    T("psar", "Parabolic SAR", "Τάση", "Wilder (1978)", parabolic_sar),
    T("donchian", "Donchian / Turtles", "Τάση", "Donchian; Dennis & Eckhardt (1983)", donchian_breakout),
    T("supertrend", "Supertrend", "Τάση", "Seban", supertrend),
    T("aroon", "Aroon", "Τάση", "Chande (1995)", aroon),
    T("trix", "TRIX", "Τάση", "Hutson (1980)", trix),
    T("vortex", "Vortex", "Τάση", "Botes & Siepman (2010)", vortex),
    T("kst", "KST", "Τάση", "Pring", kst),
    T("tsmom", "Ορμή 12 μηνών", "Τάση", "Moskowitz, Ooi & Pedersen (2012)", ts_momentum),
    T("high52", "Υψηλό 52 εβδομάδων", "Τάση", "George & Hwang (2004)", high_52w),
    T("heikin", "Heikin-Ashi", "Τάση", "Ιαπωνική τεχνική", heikin_ashi),
    T("elder", "Elder Impulse", "Τάση", "Elder (2002)", elder_impulse),
    T("rsi", "RSI", "Ορμή", "Wilder (1978)", rsi_wilder),
    T("rsi2", "RSI(2) Connors", "Ορμή", "Connors & Alvarez (2009)", connors_rsi2),
    T("stoch", "Stochastic", "Ορμή", "Lane (1950s)", stochastic),
    T("willr", "Williams %R", "Ορμή", "Williams (1973)", williams_r),
    T("cci", "CCI", "Ορμή", "Lambert (1980)", cci),
    T("uo", "Ultimate Oscillator", "Ορμή", "Williams (1976)", ultimate_osc),
    T("coppock", "Καμπύλη Coppock", "Ορμή", "Coppock (1962)", coppock),
    T("reversal", "Βραχυπρόθεσμη αναστροφή", "Ορμή", "Jegadeesh (1990), Lehmann (1990)", short_term_reversal),
    T("obv", "On-Balance Volume", "Όγκος", "Granville (1963)", obv),
    T("cmf", "Chaikin Money Flow", "Όγκος", "Chaikin", chaikin_mf),
    T("mfi", "Money Flow Index", "Όγκος", "Quong & Soudack (1989)", mfi),
    T("force", "Force Index", "Όγκος", "Elder (1993)", force_index),
    T("climax", "Κορύφωση όγκου (Wyckoff)", "Όγκος", "Wyckoff (απλοποιημένο)", volume_climax),
    T("bollinger", "Bollinger Bands", "Μεταβλητότητα", "Bollinger (2001)", bollinger),
    T("keltner", "Keltner Channels", "Μεταβλητότητα", "Keltner (1960), Raschke", keltner_breakout),
    T("volreg", "Καθεστώς μεταβλητότητας", "Μεταβλητότητα", "Moreira & Muir (2017)", volatility_regime),
    T("squeeze", "Bollinger Squeeze", "Μεταβλητότητα", "Bollinger (2001)", bollinger_squeeze),
    T("candles", "Ιαπωνικά κηροπήγια", "Μοτίβα", "Nison (1991)", candlesticks),
    T("fib", "Fibonacci retracement", "Μοτίβα", "Elliott/Fibonacci παράδοση", fibonacci),
    T("sr", "Στήριξη/Αντίσταση", "Μοτίβα", "Κλασική τεχνική ανάλυση", support_resistance),
    T("halloween", "Sell in May (Halloween)", "Εποχικότητα", "Bouman & Jacobsen (2002)", halloween),
    T("tom", "Αλλαγή μήνα", "Εποχικότητα", "Ariel (1987)", turn_of_month),
]
BY_KEY = {t.key: t for t in CATALOG}


def compute_all(d: pd.DataFrame, keys=None) -> pd.DataFrame:
    keys = keys or [t.key for t in CATALOG]
    out = {}
    for k in keys:
        s = BY_KEY[k].fn(d)
        out[k] = clip2(s.reindex(d.index).fillna(0))
    return pd.DataFrame(out, index=d.index)
