"""
Τεχνική περίληψη (σε στυλ «πίνακα σημάτων»)
==========================================
Μετράει πόσοι κινητοί μέσοι και ταλαντωτές δίνουν σήμα αγοράς / πώλησης / ουδέτερο
σε ένα χρονικό διάστημα, και υπολογίζει σημεία στήριξης/αντίστασης (pivot points).

⚠️ ΕΝΗΜΕΡΩΤΙΚΟ. Στους ελέγχους μας (RESEARCH.md) αυτά τα σήματα ΔΕΝ προέβλεψαν την
κατεύθυνση της τιμής. Η απόφαση της εφαρμογής βγαίνει από την «Προτεινόμενη θέση».
"""
import numpy as np
import pandas as pd

BUY, SELL, NEUTRAL = "Αγορά", "Πώληση", "Ουδέτερο"
LABELS = [(-0.5, "Ισχυρή πώληση"), (-0.1, "Πώληση"), (0.1, "Ουδέτερο"), (0.5, "Αγορά"), (9, "Ισχυρή αγορά")]


def _rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def stoch_rsi(c, n_rsi=14, n_stoch=14, k=3, d=3):
    """Stochastic RSI (14,14,3,3), κλίμακα 0–100: πού βρίσκεται το RSI μέσα στο εύρος των τελευταίων 14 τιμών του.
    Επιστρέφει (%K, %D). Πιο «νευρικό» από το RSI: >80 υπεραγορά, <20 υπερπώληση."""
    r = _rsi(c, n_rsi)
    lo, hi = r.rolling(n_stoch).min(), r.rolling(n_stoch).max()
    raw = (100 * (r - lo) / (hi - lo).replace(0, np.nan)).clip(0, 100)
    kk = raw.rolling(k).mean()
    return kk, kk.rolling(d).mean()


def _atr(d, n=14):
    tr = pd.concat([d.High - d.Low, (d.High - d.Close.shift()).abs(), (d.Low - d.Close.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def label(score: float) -> str:
    for th, name in LABELS:
        if score < th:
            return name
    return LABELS[-1][1]


def moving_averages(d: pd.DataFrame) -> list[dict]:
    c = d.Close
    px = float(c.iloc[-1])
    out = []
    for n in (5, 10, 20, 50, 100, 200):
        if len(c) < n:
            continue
        for kind, s in (("SMA", c.rolling(n).mean()), ("EMA", c.ewm(span=n, adjust=False).mean())):
            v = float(s.iloc[-1])
            out.append(dict(name=f"{kind} {n}", value=v, signal=BUY if px > v else SELL if px < v else NEUTRAL))
    return out


def oscillators(d: pd.DataFrame) -> list[dict]:
    c, h, l = d.Close, d.High, d.Low
    out = []

    def add(name, value, buy, sell):
        if value is None or not np.isfinite(value):
            return
        out.append(dict(name=name, value=float(value), signal=BUY if buy else SELL if sell else NEUTRAL))

    r = float(_rsi(c).iloc[-1])
    add("RSI (14)", r, r < 30, r > 70)
    r7 = float(_rsi(c, 7).iloc[-1])
    add("RSI (7)", r7, r7 < 20, r7 > 80)
    lo9, hi9 = l.rolling(9).min(), h.rolling(9).max()
    k = (100 * (c - lo9) / (hi9 - lo9).replace(0, np.nan)).rolling(6).mean()
    add("Stochastic (9,6)", k.iloc[-1], k.iloc[-1] < 20, k.iloc[-1] > 80)
    sk, sd = stoch_rsi(c)
    a, b = sk.iloc[-1], sd.iloc[-1]
    add("Stoch RSI (14)", a, a < 20 and a > b, a > 80 and a < b)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = macd.ewm(span=9, adjust=False).mean()
    add("MACD (12,26)", macd.iloc[-1], macd.iloc[-1] > sig.iloc[-1], macd.iloc[-1] < sig.iloc[-1])
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    atr = _atr(d)
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    mdi = 100 * mdm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    adx = (100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)).ewm(alpha=1 / 14, adjust=False).mean()
    a = adx.iloc[-1]
    add("ADX (14)", a, a > 25 and pdi.iloc[-1] > mdi.iloc[-1], a > 25 and pdi.iloc[-1] < mdi.iloc[-1])
    hi14, lo14 = h.rolling(14).max(), l.rolling(14).min()
    wr = -100 * (hi14 - c) / (hi14 - lo14).replace(0, np.nan)
    add("Williams %R", wr.iloc[-1], wr.iloc[-1] < -80, wr.iloc[-1] > -20)
    tp = (h + l + c) / 3
    md = tp.rolling(14).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (tp - tp.rolling(14).mean()) / (0.015 * md.replace(0, np.nan))
    add("CCI (14)", cci.iloc[-1], cci.iloc[-1] < -100, cci.iloc[-1] > 100)
    roc = 100 * (c / c.shift(12) - 1)
    add("ROC (12)", roc.iloc[-1], roc.iloc[-1] > 0, roc.iloc[-1] < 0)
    bp = c - np.minimum(l, c.shift())
    trr = np.maximum(h, c.shift()) - np.minimum(l, c.shift())
    avg = lambda n: bp.rolling(n).sum() / trr.rolling(n).sum()
    uo = 100 * (4 * avg(7) + 2 * avg(14) + avg(28)) / 7
    add("Ultimate Oscillator", uo.iloc[-1], uo.iloc[-1] < 30, uo.iloc[-1] > 70)
    e13 = c.ewm(span=13, adjust=False).mean()
    bbp = (h - e13) + (l - e13)
    add("Bull/Bear Power (13)", bbp.iloc[-1], bbp.iloc[-1] > 0, bbp.iloc[-1] < 0)
    return out


def summary(d: pd.DataFrame) -> dict:
    """Σύνοψη για ένα χρονικό διάστημα: σκορ −1…+1 και ετικέτα, ξεχωριστά για μέσους και ταλαντωτές."""
    d = d.dropna(subset=["Close"])
    if len(d) < 30:
        return {}
    ma, osc = moving_averages(d), oscillators(d)

    def part(rows):
        b = sum(r["signal"] == BUY for r in rows)
        s = sum(r["signal"] == SELL for r in rows)
        n = sum(r["signal"] == NEUTRAL for r in rows)
        sc = (b - s) / max(len(rows), 1)
        return dict(buy=b, sell=s, neutral=n, score=sc, label=label(sc), rows=rows)

    pm, po = part(ma), part(osc)
    sc = (pm["score"] + po["score"]) / 2
    return dict(ma=pm, osc=po, score=sc, label=label(sc))


def pivot_levels(H: float, L: float, C: float, O: float | None = None) -> pd.DataFrame:
    """Σημεία pivot σε 5 συστήματα από υψηλό/χαμηλό/κλείσιμο (και άνοιγμα για DeMark)."""
    P = (H + L + C) / 3
    R = H - L
    rows = {
        "Κλασικά": [L - 2 * (H - P), P - R, 2 * P - H, P, 2 * P - L, P + R, H + 2 * (P - L)],
        "Fibonacci": [P - R, P - 0.618 * R, P - 0.382 * R, P, P + 0.382 * R, P + 0.618 * R, P + R],
        "Camarilla": [C - R * 1.1 / 4, C - R * 1.1 / 6, C - R * 1.1 / 12, P, C + R * 1.1 / 12, C + R * 1.1 / 6,
                      C + R * 1.1 / 4],
    }
    W = (H + L + 2 * C) / 4
    rows["Woodie"] = [L - 2 * (H - W), W - R, 2 * W - H, W, 2 * W - L, W + R, H + 2 * (W - L)]
    if O is not None:
        X = H + 2 * L + C if C < O else 2 * H + L + C if C > O else H + L + 2 * C
        rows["DeMark"] = [np.nan, np.nan, X / 2 - H, X / 4, X / 2 - L, np.nan, np.nan]
    return pd.DataFrame(rows, index=["S3", "S2", "S1", "Pivot", "R1", "R2", "R3"]).T


def pivots(d: pd.DataFrame) -> pd.DataFrame:
    """Σημεία pivot από το προηγούμενο ολοκληρωμένο κερί."""
    p = d.iloc[-2] if len(d) > 1 else d.iloc[-1]
    return pivot_levels(float(p.High), float(p.Low), float(p.Close), float(p.Open))


def fibonacci(high: float, low: float, uptrend: bool = True) -> pd.DataFrame:
    """Επίπεδα επαναφοράς (retracement) και επέκτασης (extension) Fibonacci."""
    R = high - low
    ret = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]
    ext = [1.272, 1.618, 2.0, 2.618]
    if uptrend:      # άνοδος από low σε high: επαναφορά προς τα κάτω, επέκταση πάνω από high
        r = [(f"{x:.1%}", high - x * R) for x in ret]
        e = [(f"{x:.1%}", low + x * R) for x in ext]
    else:
        r = [(f"{x:.1%}", low + x * R) for x in ret]
        e = [(f"{x:.1%}", high - x * R) for x in ext]
    return pd.DataFrame([("Επαναφορά", k, v) for k, v in r] + [("Επέκταση", k, v) for k, v in e],
                        columns=["Τύπος", "Επίπεδο", "Τιμή"])


# ------------------------------ σχηματισμοί κεριών ------------------------------
UPS, DOWNS, UNDEC = "Ανοδικός", "Καθοδικός", "Αναποφάσιστος"


def patterns(d: pd.DataFrame, lookback: int = 15) -> list[dict]:
    """Κλασικοί ιαπωνικοί σχηματισμοί κεριών (S. Nison, 1991) στα τελευταία `lookback` κεριά.
    ⚠️ Ενημερωτικό: δεν έδειξαν προβλεπτική αξία στους ελέγχους μας."""
    o, h, l, c = d.Open.values, d.High.values, d.Low.values, d.Close.values
    n = len(d)
    out = []
    for i in range(max(5, n - lookback), n):
        body, rng = abs(c[i] - o[i]), h[i] - l[i]
        if rng <= 0:
            continue
        up_sh, lo_sh = h[i] - max(o[i], c[i]), min(o[i], c[i]) - l[i]
        fell, rose = c[i - 1] < c[i - 5], c[i - 1] > c[i - 5]
        green, red = c[i] > o[i], c[i] < o[i]
        pg, pr = c[i - 1] > o[i - 1], c[i - 1] < o[i - 1]
        pb = abs(c[i - 1] - o[i - 1])
        found = []
        if body <= 0.1 * rng:
            found.append(("Doji", UNDEC))
        elif body >= 0.95 * rng:
            found.append(("Marubozu", UPS if green else DOWNS))
        if body > 0 and lo_sh >= 2 * body and up_sh <= 0.3 * body + 0.05 * rng:
            found.append(("Σφυρί (Hammer)", UPS) if fell else ("Κρεμασμένος (Hanging man)", DOWNS) if rose else None)
        if body > 0 and up_sh >= 2 * body and lo_sh <= 0.3 * body + 0.05 * rng:
            found.append(("Ανεστραμμένο σφυρί", UPS) if fell else ("Πεφταστέρι (Shooting star)", DOWNS) if rose else None)
        if pr and green and o[i] <= c[i - 1] and c[i] >= o[i - 1] and body > pb:
            found.append(("Ανοδική αγκαλιά (Engulfing)", UPS))
        if pg and red and o[i] >= c[i - 1] and c[i] <= o[i - 1] and body > pb:
            found.append(("Καθοδική αγκαλιά (Engulfing)", DOWNS))
        if pb > 0 and body < 0.5 * pb and max(o[i], c[i]) <= max(o[i - 1], c[i - 1]) and min(o[i], c[i]) >= min(o[i - 1], c[i - 1]):
            if pr and green:
                found.append(("Ανοδικό Harami", UPS))
            elif pg and red:
                found.append(("Καθοδικό Harami", DOWNS))
        if i >= 2:
            b2 = abs(c[i - 2] - o[i - 2])
            mid2 = (o[i - 2] + c[i - 2]) / 2
            if c[i - 2] < o[i - 2] and pb < 0.5 * b2 and green and c[i] > mid2:
                found.append(("Πρωινό αστέρι (Morning star)", UPS))
            if c[i - 2] > o[i - 2] and pb < 0.5 * b2 and red and c[i] < mid2:
                found.append(("Βραδινό αστέρι (Evening star)", DOWNS))
            if all(c[j] > o[j] for j in (i - 2, i - 1, i)) and c[i] > c[i - 1] > c[i - 2] \
                    and o[i] > o[i - 1] > o[i - 2]:
                found.append(("Τρεις λευκοί στρατιώτες", UPS))
            if all(c[j] < o[j] for j in (i - 2, i - 1, i)) and c[i] < c[i - 1] < c[i - 2] \
                    and o[i] < o[i - 1] < o[i - 2]:
                found.append(("Τρία μαύρα κοράκια", DOWNS))
        for f in found:
            if f:
                out.append(dict(date=d.index[i], pattern=f[0], signal=f[1]))
    return out[::-1]


def resample(d: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Ημερήσια → εβδομαδιαία ('W') ή μηνιαία ('ME') κεριά."""
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    return d[list(agg)].resample(rule).agg(agg).dropna(subset=["Close"])
