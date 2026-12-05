#!/usr/bin/env python3
"""
Bot Τεχνικής Ανάλυσης Μετοχών – βασισμένο σε καθιερωμένες θεωρίες
===================================================================
Κάθε σήμα προέρχεται από αναγνωρισμένη θεωρία/δείκτη, με τους κανόνες
όπως τους διατύπωσε ο δημιουργός τους:

  1. Θεωρία Dow             – Charles Dow / W. P. Hamilton, R. Rhea "The Dow Theory" (1932)
  2. Κινητοί μέσοι (Golden/Death Cross) – κανόνες J. Granville (1960)
  3. RSI                    – J. Welles Wilder, "New Concepts in Technical Trading Systems" (1978)
  4. ADX / DMI (ισχύς τάσης) – J. Welles Wilder (1978)
  5. MACD                   – Gerald Appel (τέλη δεκαετίας 1970)
  6. Bollinger Bands        – John Bollinger, "Bollinger on Bollinger Bands" (2001)
  7. On-Balance Volume      – Joseph Granville, "Granville's New Key to Stock Market Profits" (1963)
  8. Ichimoku Kinko Hyo     – Goichi Hosoda (δημοσίευση 1969)

ΠΡΟΣΟΧΗ: Εκπαιδευτικό εργαλείο. ΔΕΝ είναι επενδυτική συμβουλή.

Αυτό το αρχείο είναι ο «πυρήνας». Το χρησιμοποιούν τα bot.py, app.py,
telegram_bot.py και validate.py.
"""

import os
from dataclasses import dataclass

import numpy as np
import pandas as pd

PERIOD = "2y"            # ιστορικό που κατεβάζει
# Ρυθμίσεις επιλεγμένες με έλεγχο walk-forward σε πραγματικά δεδομένα
# (επιλογή με 2006-2015, επιβεβαίωση σε 2016-2026 που δεν «είδε» ο αλγόριθμος):
BUY_THRESHOLD = 2        # σκορ >= 2  -> ΑΓΟΡΑ (αν ισχύει και το φίλτρο τάσης)
SELL_THRESHOLD = -4      # σκορ <= -4 -> ΠΩΛΗΣΗ
TREND_FILTER = True      # αγορά μόνο όταν τιμή > SMA200 (Faber, 2007)
CONFIRM_DAYS = 1         # ημέρες επιβεβαίωσης πριν την αγορά
ATR_STOP = 0.0           # trailing stop σε ATR (0 = όχι· στους ελέγχους χειροτέρευε τα αποτελέσματα)


# =================================================================
#  Δεδομένα
# =================================================================
def drop_unfinished_bar(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Αν η αγορά είναι ακόμα ανοιχτή, το σημερινό κερί είναι μισό και αλλάζει τα σήματα.
    Το αφαιρούμε, ώστε η ανάλυση να βασίζεται πάντα σε ολοκληρωμένες ημέρες."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from exchanges import exchange_of
    ex = exchange_of(ticker)
    now = datetime.now(ZoneInfo(ex.tz))
    hh, mm = ex.close
    closed = now.hour * 60 + now.minute >= hh * 60 + mm + 15   # +15' για καθυστέρηση δεδομένων
    if len(df) and df.index[-1].date() == now.date() and not closed:
        return df.iloc[:-1]
    return df


def fetch_prices(ticker: str, period: str = PERIOD) -> pd.DataFrame:
    import yfinance as yf
    df = yf.download(ticker, period=period, interval="1d",
                     auto_adjust=True, progress=False)
    if df.empty:
        raise ValueError(f"Δεν βρέθηκαν δεδομένα για «{ticker}». "
                         "Έλεγξε το σύμβολο (ελληνικές μετοχές: κατάληξη .AT, π.χ. OPAP.AT).")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    return drop_unfinished_bar(df, ticker)


def company_name(ticker: str) -> str:
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info
        return info.get("longName") or info.get("shortName") or ticker
    except Exception:
        return ticker


def search_ticker(query: str, max_results: int = 8) -> list[tuple[str, str, str]]:
    """Αναζήτηση συμβόλου με όνομα εταιρείας (π.χ. 'ΟΠΑΠ', 'Apple') σε όλα τα χρηματιστήρια."""
    if os.getenv("DEMO") == "1":
        q = query.upper().replace(" ", "")[:5]
        return [(f"{q}.AT", f"{query} Demo ΑΕ", "ATH"), (q, f"{query} Inc.", "NMS"),
                (f"{q}.DE", f"{query} AG", "GER")]
    try:
        import yfinance as yf
        quotes = yf.Search(query, max_results=max_results).quotes
        return [(q.get("symbol", ""), q.get("shortname") or q.get("longname") or "",
                 q.get("exchange", "")) for q in quotes if q.get("symbol")]
    except Exception:
        return []


def demo_prices(seed: int = 0, n: int = 500, crypto: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.0004, 0.035 if crypto else 0.018, n) + 0.008 * np.sin(np.arange(n) / 30)
    close = 100 * np.exp(np.cumsum(rets))
    spread = np.abs(rng.normal(0, 0.012, n))
    idx = (pd.date_range if crypto else pd.bdate_range)(end=pd.Timestamp.today().normalize(), periods=n)
    vol = rng.integers(500_000, 2_000_000, n) * (1 + 3 * np.abs(rets))
    return pd.DataFrame({"Open": close * (1 - rets / 2), "High": close * (1 + spread),
                         "Low": close * (1 - spread), "Close": close, "Volume": vol},
                        index=idx)


# =================================================================
#  Δείκτες
# =================================================================
def wilder(s: pd.Series, n: int) -> pd.Series:
    """Εξομάλυνση Wilder (όπως στο βιβλίο του 1978)."""
    return s.ewm(alpha=1 / n, adjust=False).mean()


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    h, l, c, v = df["High"], df["Low"], df["Close"], df["Volume"]

    # Κινητοί μέσοι
    df["SMA50"] = c.rolling(50).mean()
    df["SMA200"] = c.rolling(200).mean()

    # RSI(14) – Wilder
    d = c.diff()
    rs = wilder(d.clip(lower=0), 14) / wilder(-d.clip(upper=0), 14).replace(0, np.nan)
    df["RSI"] = 100 - 100 / (1 + rs)

    # ADX(14), +DI, -DI – Wilder
    up, dn = h.diff(), -l.diff()
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = wilder(tr, 14)
    df["ATR"] = atr
    df["+DI"] = 100 * wilder(pd.Series(plus_dm, index=df.index), 14) / atr
    df["-DI"] = 100 * wilder(pd.Series(minus_dm, index=df.index), 14) / atr
    dx = 100 * (df["+DI"] - df["-DI"]).abs() / (df["+DI"] + df["-DI"]).replace(0, np.nan)
    df["ADX"] = wilder(dx, 14)

    # MACD(12,26,9) – Appel
    df["MACD"] = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    df["MACD_sig"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_hist"] = df["MACD"] - df["MACD_sig"]

    # Bollinger(20,2) – Bollinger
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std(ddof=0)
    df["BB_mid"], df["BB_up"], df["BB_low"] = mid, mid + 2 * sd, mid - 2 * sd
    df["BB_pctB"] = (c - df["BB_low"]) / (df["BB_up"] - df["BB_low"])
    df["BB_width"] = (df["BB_up"] - df["BB_low"]) / mid

    # OBV – Granville
    df["OBV"] = (np.sign(c.diff()).fillna(0) * v).cumsum()

    # Ichimoku(9,26,52) – Hosoda
    mid_hl = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    df["Tenkan"], df["Kijun"] = mid_hl(9), mid_hl(26)
    df["SpanA"] = ((df["Tenkan"] + df["Kijun"]) / 2).shift(26)
    df["SpanB"] = mid_hl(52).shift(26)
    return df


# =================================================================
#  Θεωρίες – η καθεμία επιστρέφει σκορ από -2 έως +2 και εξήγηση
# =================================================================
@dataclass
class Verdict:
    theory: str
    score: int
    text: str


def theory_dow(df: pd.DataFrame) -> Verdict:
    """Ανοδική τάση = υψηλότερες κορυφές & υψηλότεροι πάτοι. Ο όγκος πρέπει να επιβεβαιώνει."""
    recent = df.tail(150)
    h, l, k = recent["High"], recent["Low"], 5
    is_peak = h == h.rolling(2 * k + 1, center=True).max()
    is_trough = l == l.rolling(2 * k + 1, center=True).min()
    peaks, troughs = h[is_peak].tail(2), l[is_trough].tail(2)
    if len(peaks) < 2 or len(troughs) < 2:
        return Verdict("Θεωρία Dow", 0, "Δεν υπάρχουν αρκετές κορυφές/πάτοι για συμπέρασμα.")

    hh, hl = peaks.iloc[1] > peaks.iloc[0], troughs.iloc[1] > troughs.iloc[0]
    lh, ll = peaks.iloc[1] < peaks.iloc[0], troughs.iloc[1] < troughs.iloc[0]

    last20 = df.tail(20)
    up_vol = last20.loc[last20["Close"].diff() > 0, "Volume"].mean()
    dn_vol = last20.loc[last20["Close"].diff() < 0, "Volume"].mean()

    if hh and hl:
        conf = up_vol > dn_vol
        return Verdict("Θεωρία Dow", 2 if conf else 1,
                       "Υψηλότερες κορυφές και πάτοι → ανοδική τάση"
                       + (" με επιβεβαίωση από όγκο." if conf else ", αλλά ο όγκος δεν επιβεβαιώνει."))
    if lh and ll:
        conf = dn_vol > up_vol
        return Verdict("Θεωρία Dow", -2 if conf else -1,
                       "Χαμηλότερες κορυφές και πάτοι → καθοδική τάση"
                       + (" με επιβεβαίωση από όγκο." if conf else ", αλλά ο όγκος δεν επιβεβαιώνει."))
    return Verdict("Θεωρία Dow", 0, "Μικτή εικόνα κορυφών/πάτων → δεν υπάρχει σαφής τάση.")


def theory_moving_averages(df: pd.DataFrame) -> Verdict:
    r, c = df.iloc[-1], df["Close"].iloc[-1]
    if pd.isna(r.SMA200):
        return Verdict("Κινητοί μέσοι 50/200", 0, "Λιγότερες από 200 ημέρες ιστορικού.")
    cross = (np.sign(df["SMA50"] - df["SMA200"]).diff().tail(10) != 0).any()
    if r.SMA50 > r.SMA200 and c > r.SMA200:
        return Verdict("Κινητοί μέσοι 50/200", 2 if cross else 1,
                       ("Πρόσφατο Golden Cross! " if cross else "") +
                       "SMA50 πάνω από SMA200 και τιμή πάνω από SMA200 → μακροπρόθεσμα ανοδικά.")
    if r.SMA50 < r.SMA200 and c < r.SMA200:
        return Verdict("Κινητοί μέσοι 50/200", -2 if cross else -1,
                       ("Πρόσφατο Death Cross! " if cross else "") +
                       "SMA50 κάτω από SMA200 και τιμή κάτω από SMA200 → μακροπρόθεσμα καθοδικά.")
    return Verdict("Κινητοί μέσοι 50/200", 0, "Η τιμή και οι μέσοι δίνουν αντικρουόμενα σήματα.")


def theory_rsi(df: pd.DataFrame) -> Verdict:
    rsi, prev = df["RSI"].iloc[-1], df["RSI"].iloc[-2]
    # Wilder: >70 υπεραγορά, <30 υπερπώληση. Ισχυρότερο σήμα όταν βγαίνει από τη ζώνη.
    if prev < 30 <= rsi:
        return Verdict("RSI (Wilder)", 2, f"RSI {rsi:.0f}: βγήκε από την υπερπώληση (<30) → σήμα αγοράς.")
    if prev > 70 >= rsi:
        return Verdict("RSI (Wilder)", -2, f"RSI {rsi:.0f}: βγήκε από την υπεραγορά (>70) → σήμα πώλησης.")
    if rsi < 30:
        return Verdict("RSI (Wilder)", 1, f"RSI {rsi:.0f}: υπερπουλημένη (<30), πιθανή ανάκαμψη.")
    if rsi > 70:
        return Verdict("RSI (Wilder)", -1, f"RSI {rsi:.0f}: υπεραγορασμένη (>70), πιθανή διόρθωση.")
    return Verdict("RSI (Wilder)", 0, f"RSI {rsi:.0f}: ουδέτερη ζώνη (30–70).")


def theory_adx(df: pd.DataFrame) -> Verdict:
    r = df.iloc[-1]
    if r.ADX < 20:
        return Verdict("ADX/DMI (Wilder)", 0,
                       f"ADX {r.ADX:.0f} < 20: αδύναμη τάση / πλάγια αγορά. "
                       "Τα σήματα τάσης είναι λιγότερο αξιόπιστα.")
    strong = r.ADX >= 25
    if r["+DI"] > r["-DI"]:
        return Verdict("ADX/DMI (Wilder)", 2 if strong else 1,
                       f"ADX {r.ADX:.0f}, +DI > −DI → {'ισχυρή ' if strong else ''}ανοδική τάση.")
    return Verdict("ADX/DMI (Wilder)", -2 if strong else -1,
                   f"ADX {r.ADX:.0f}, −DI > +DI → {'ισχυρή ' if strong else ''}καθοδική τάση.")


def theory_macd(df: pd.DataFrame) -> Verdict:
    m, s = df["MACD"], df["MACD_sig"]
    above = m > s
    crossed_recently = (above.astype(int).diff().tail(3) != 0).any()
    if above.iloc[-1]:
        sc = 2 if crossed_recently else 1
        txt = "Πρόσφατη διασταύρωση MACD πάνω από τη γραμμή σήματος → αγορά." if crossed_recently \
            else "MACD πάνω από τη γραμμή σήματος → θετική ορμή."
    else:
        sc = -2 if crossed_recently else -1
        txt = "Πρόσφατη διασταύρωση MACD κάτω από τη γραμμή σήματος → πώληση." if crossed_recently \
            else "MACD κάτω από τη γραμμή σήματος → αρνητική ορμή."
    txt += f" (MACD {'>' if m.iloc[-1] > 0 else '<'} 0)"
    return Verdict("MACD (Appel)", sc, txt)


def theory_bollinger(df: pd.DataFrame) -> Verdict:
    r = df.iloc[-1]
    squeeze = r.BB_width <= df["BB_width"].tail(126).min() * 1.1
    note = " Bollinger Squeeze: η μεταβλητότητα είναι στο χαμηλό 6 μηνών, συχνά ακολουθεί έντονη κίνηση." \
        if squeeze else ""
    # Bollinger: το άγγιγμα της ζώνης ΔΕΝ είναι από μόνο του σήμα. Σε πλάγια αγορά (ADX<20)
    # λειτουργεί ως επιστροφή στον μέσο. Σε τάση, η ζώνη δείχνει δύναμη.
    ranging = r.ADX < 20
    if r.BB_pctB < 0:
        return Verdict("Bollinger Bands", 1 if ranging else 0,
                       f"Τιμή κάτω από την κάτω ζώνη (%b={r.BB_pctB:.2f})."
                       + (" Σε πλάγια αγορά → πιθανή επιστροφή προς τα πάνω." if ranging
                          else " Σε τάση δεν είναι από μόνο του σήμα αγοράς.") + note)
    if r.BB_pctB > 1:
        return Verdict("Bollinger Bands", -1 if ranging else 0,
                       f"Τιμή πάνω από την πάνω ζώνη (%b={r.BB_pctB:.2f})."
                       + (" Σε πλάγια αγορά → πιθανή επιστροφή προς τα κάτω." if ranging
                          else " Σε τάση δείχνει δύναμη, όχι απαραίτητα πώληση.") + note)
    return Verdict("Bollinger Bands", 0, f"Τιμή μέσα στις ζώνες (%b={r.BB_pctB:.2f})." + note)


def theory_obv(df: pd.DataFrame) -> Verdict:
    # Granville: «ο όγκος προηγείται της τιμής». Συγκρίνουμε την κατεύθυνση OBV και τιμής (20 ημέρες).
    obv_up = df["OBV"].iloc[-1] > df["OBV"].iloc[-21]
    px_up = df["Close"].iloc[-1] > df["Close"].iloc[-21]
    if obv_up and px_up:
        return Verdict("OBV (Granville)", 1, "Τιμή και OBV ανεβαίνουν → ο όγκος επιβεβαιώνει την άνοδο.")
    if not obv_up and not px_up:
        return Verdict("OBV (Granville)", -1, "Τιμή και OBV πέφτουν → ο όγκος επιβεβαιώνει την πτώση.")
    if obv_up and not px_up:
        return Verdict("OBV (Granville)", 2, "Θετική απόκλιση: πέφτει η τιμή αλλά ανεβαίνει το OBV → συσσώρευση.")
    return Verdict("OBV (Granville)", -2, "Αρνητική απόκλιση: ανεβαίνει η τιμή αλλά πέφτει το OBV → διανομή.")


def theory_ichimoku(df: pd.DataFrame) -> Verdict:
    r = df.iloc[-1]
    if pd.isna(r.SpanB):
        return Verdict("Ichimoku (Hosoda)", 0, "Ανεπαρκές ιστορικό.")
    top, bot = max(r.SpanA, r.SpanB), min(r.SpanA, r.SpanB)
    tk_bull = r.Tenkan > r.Kijun
    if r.Close > top:
        return Verdict("Ichimoku (Hosoda)", 2 if tk_bull else 1,
                       "Τιμή πάνω από το σύννεφο (Kumo)"
                       + (" και Tenkan > Kijun → ισχυρό ανοδικό." if tk_bull else ", αλλά Tenkan < Kijun."))
    if r.Close < bot:
        return Verdict("Ichimoku (Hosoda)", -2 if not tk_bull else -1,
                       "Τιμή κάτω από το σύννεφο (Kumo)"
                       + (" και Tenkan < Kijun → ισχυρό καθοδικό." if not tk_bull else ", αλλά Tenkan > Kijun."))
    return Verdict("Ichimoku (Hosoda)", 0, "Τιμή μέσα στο σύννεφο → ουδέτερη/αβέβαιη ζώνη.")


THEORIES = [theory_dow, theory_moving_averages, theory_adx, theory_ichimoku,
            theory_macd, theory_rsi, theory_bollinger, theory_obv]


def evaluate(df: pd.DataFrame) -> list[Verdict]:
    return [t(df) for t in THEORIES]


def decision(total: int, trend_ok: bool = True) -> str:
    if total >= BUY_THRESHOLD and (trend_ok or not TREND_FILTER):
        return "🟢 ΑΓΟΡΑ"
    if total <= SELL_THRESHOLD:
        return "🔴 ΠΩΛΗΣΗ"
    return "⚪ ΑΝΑΜΟΝΗ"


# =================================================================
#  Ιστορικό σημάτων (χωρίς «κλέψιμο» από το μέλλον)
# =================================================================
WARMUP = 260  # ημέρες που χρειάζονται για SMA200 & Ichimoku


def score_history(df: pd.DataFrame, start: int = WARMUP) -> pd.Series:
    """Συνολικό σκορ για κάθε ημέρα, με δεδομένα ΜΟΝΟ μέχρι εκείνη την ημέρα."""
    totals = [sum(v.score for v in evaluate(df.iloc[: i + 1])) for i in range(start, len(df))]
    return pd.Series(totals, index=df.index[start:], dtype=float)


# =================================================================
#  Backtest με επιβεβαίωση σήματος και stop-loss βάσει ATR (Wilder)
# =================================================================
def backtest(df: pd.DataFrame, scores: pd.Series | None = None, confirm: int = CONFIRM_DAYS,
             atr_stop: float = ATR_STOP, cost: float = 0.001, buy_th: float | None = None,
             exit_th: float | None = None, trend_filter: bool = TREND_FILTER) -> dict:
    """
    Είσοδος: σκορ >= buy_th για `confirm` συνεχόμενες ημέρες (+ τιμή > SMA200 αν trend_filter).
    Έξοδος:  σκορ <= exit_th ή trailing stop (μέγιστο − atr_stop × ATR), αν atr_stop > 0.
    Εκτέλεση στο κλείσιμο της επόμενης ημέρας (ρεαλιστικό), προμήθεια `cost` ανά κίνηση.
    """
    if scores is None:
        scores = score_history_fast(df)
    buy_th = BUY_THRESHOLD if buy_th is None else buy_th
    exit_th = SELL_THRESHOLD if exit_th is None else exit_th
    sub = df.loc[scores.index]
    above200 = (sub["Close"] > sub["SMA200"]).values
    close, atr = sub["Close"].values, sub["ATR"].values
    s = scores.values

    pos, peak, wait_reset = 0, 0.0, False
    held, trades, entry_px = [], [], 0.0
    for i in range(len(sub)):
        if pos:
            peak = max(peak, close[i])
            stop_hit = atr_stop and close[i] < peak - atr_stop * atr[i]
            if s[i] <= exit_th or stop_hit:
                pos = 0
                wait_reset = bool(stop_hit)
                trades.append({"έξοδος": sub.index[i].date(), "απόδοση": close[i] / entry_px - 1,
                               "λόγος": "stop-loss" if stop_hit else "σήμα πώλησης"})
        else:
            if wait_reset and s[i] < buy_th:
                wait_reset = False
            trend_ok = above200[i] or not trend_filter
            if (not wait_reset and trend_ok and i >= confirm - 1
                    and all(s[i - k] >= buy_th for k in range(confirm))):
                pos, peak, entry_px = 1, close[i], close[i]
                trades.append({"είσοδος": sub.index[i].date()})
        held.append(pos)

    position = pd.Series(held, index=sub.index, dtype=float).shift(1).fillna(0)
    rets = sub["Close"].pct_change().fillna(0)
    moves = position.diff().abs().fillna(0)
    equity = (1 + rets * position - moves * cost).cumprod()
    hold = (1 + rets).cumprod()
    closed = [t for t in trades if "απόδοση" in t]
    years = max(len(sub) / 252, 1e-9)
    daily = rets * position - moves * cost
    sharpe = float(np.sqrt(252) * daily.mean() / daily.std()) if daily.std() > 0 else 0.0
    sharpe_hold = float(np.sqrt(252) * rets.mean() / rets.std()) if rets.std() > 0 else 0.0
    return {
        "days": len(sub), "years": years,
        "strategy": float(equity.iloc[-1] - 1), "buy_hold": float(hold.iloc[-1] - 1),
        "cagr": float(equity.iloc[-1] ** (1 / years) - 1),
        "cagr_hold": float(hold.iloc[-1] ** (1 / years) - 1),
        "max_dd": float((equity / equity.cummax() - 1).min()),
        "max_dd_hold": float((hold / hold.cummax() - 1).min()),
        "trades": len(closed),
        "win_rate": float(np.mean([t["απόδοση"] > 0 for t in closed])) if closed else float("nan"),
        "exposure": float(position.mean()), "sharpe": sharpe, "sharpe_hold": sharpe_hold,
        "equity": equity, "hold": hold, "position": position,
    }


def signal_stats(df: pd.DataFrame, scores: pd.Series, horizon: int = 20) -> dict:
    """Πόσο συχνά «έπεσε μέσα» κάθε νέο σήμα στις επόμενες `horizon` ημέρες."""
    close = df["Close"].reindex(scores.index)
    fwd = close.shift(-horizon) / close - 1
    sig = signal_series(df, scores)
    new_buy = (sig == 1) & (sig.shift(1) != 1)
    new_sell = (sig == -1) & (sig.shift(1) != -1)
    b, s_ = fwd[new_buy].dropna(), fwd[new_sell].dropna()
    return {"horizon": horizon, "base_up": float((fwd.dropna() > 0).mean()),
            "base_ret": float(fwd.dropna().mean()),
            "buy_n": len(b), "buy_hit": float((b > 0).mean()) if len(b) else float("nan"),
            "buy_ret": float(b.mean()) if len(b) else float("nan"),
            "sell_n": len(s_), "sell_hit": float((s_ < 0).mean()) if len(s_) else float("nan"),
            "sell_ret": float(s_.mean()) if len(s_) else float("nan")}


# =================================================================
#  Βοηθητικά
# =================================================================
def get_data(ticker: str, period: str = PERIOD, demo: bool = False, seed: int = 0):
    """Επιστρέφει (df με δείκτες, όνομα εταιρείας). DEMO=1 → τεχνητά δεδομένα."""
    if demo or os.getenv("DEMO") == "1":
        seed = seed or abs(hash(ticker)) % 1000
        import crypto
        return add_indicators(demo_prices(seed, int(os.getenv("DEMO_DAYS", "750")), crypto.is_crypto(ticker))), f"{ticker} (demo)"
    return add_indicators(fetch_prices(ticker, period)), company_name(ticker)


def trend_ok(df: pd.DataFrame) -> bool:
    r = df.iloc[-1]
    return bool(pd.isna(r.SMA200) or r.Close > r.SMA200)


def analyze(df: pd.DataFrame) -> tuple[list[Verdict], int, str]:
    verdicts = evaluate(df)
    total = sum(v.score for v in verdicts)
    return verdicts, total, decision(total, trend_ok(df))


def signal_series(df: pd.DataFrame, scores: pd.Series) -> pd.Series:
    """+1 = ΑΓΟΡΑ, −1 = ΠΩΛΗΣΗ, 0 = ΑΝΑΜΟΝΗ για κάθε ημέρα (ίδιοι κανόνες με το decision)."""
    d = df.loc[scores.index]
    ok = (d["Close"] > d["SMA200"]) | d["SMA200"].isna() | (not TREND_FILTER)
    return pd.Series(np.select([(scores >= BUY_THRESHOLD) & ok, scores <= SELL_THRESHOLD], [1, -1], 0),
                     index=scores.index)


def stop_level(df: pd.DataFrame, mult: float = 3.0) -> float:
    """Προτεινόμενο stop-loss: πρόσφατο μέγιστο 22 ημερών − mult × ATR (Chandelier exit)."""
    return float(df["High"].tail(22).max() - mult * df["ATR"].iloc[-1])


def report(ticker: str, df: pd.DataFrame, name: str = "", do_backtest: bool = False,
           compact: bool = False) -> str:
    """Αναφορά κειμένου (Telegram / γραμμή εντολών). Κύριο: η πρόγνωση v3· το κλασικό σκορ είναι ενημερωτικό."""
    import forecast as F
    fc = F.forecast(df)
    last = df.iloc[-1]
    chg = df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1
    sep = "" if compact else "=" * 60
    out = [sep, f"📊 {ticker}" + (f" – {name}" if name and name != ticker else ""),
           f"{fc['date']} | Τιμή {last.Close:.2f} ({chg:+.2%})", sep,
           f"Προτεινόμενη θέση: {fc['exposure']:.0%} · {fc['action']}",
           f"Κίνδυνος πτώσης >10% (20 ημ.): {F.risk_text(fc['drop_risk'])} {fc['drop_risk_label']}",
           f"Εύρος 20 ημ.: 68% {fc['range68'][0]:,.2f}–{fc['range68'][1]:,.2f} · 95% {fc['range95'][0]:,.2f}–{fc['range95'][1]:,.2f}"]
    if not compact:
        out += ["", "🔮 Εξήγηση"] + [f"• {x}" for x in F.explain(fc)]
    verdicts, total, dec = analyze(df)
    out += ["", f"Κλασικό σκορ 8 θεωριών (ενημερωτικό, όχι απόφαση): {total:+d} / ±16 → {dec}"]
    if not compact:
        for v in verdicts:
            icon = {2: "🟩🟩", 1: "🟩", 0: "⬜", -1: "🟥", -2: "🟥🟥"}[v.score]
            out.append(f"{icon} {v.theory:<22} [{v.score:+d}] {v.text}")
    if do_backtest and len(df) > 300:
        bt = F.backtest_exposure(df)
        out += ["", f"Backtest προτεινόμενης θέσης: {bt['cagr']:+.1%}/έτος vs κράτηση {bt['cagr_hold']:+.1%} · "
                    f"μέγ. πτώση {bt['max_dd']:.1%} vs {bt['max_dd_hold']:.1%} · Sharpe {bt['sharpe']:.2f} vs {bt['sharpe_hold']:.2f}"]
    out.append("\n(Εκπαιδευτικό εργαλείο – όχι επενδυτική συμβουλή)")
    return "\n".join(x for x in out if x is not None)


def next_earnings(ticker: str):
    """Επόμενη ημερομηνία ανακοίνωσης αποτελεσμάτων (αν τη γνωρίζει το Yahoo), αλλιώς None."""
    if os.getenv("DEMO") == "1":
        return None
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if dates:
            d = pd.Timestamp(dates[0]).date()
            return d if d >= pd.Timestamp.today().date() else None
    except Exception:
        return None
    return None


# =================================================================
#  Γρήγορος υπολογισμός σκορ για όλες τις ημέρες (ίδια αποτελέσματα
#  με το score_history, ~100x ταχύτερα – για backtest & βελτιστοποίηση)
# =================================================================
def theory_scores_fast(df: pd.DataFrame) -> pd.DataFrame:
    """Σκορ κάθε θεωρίας για κάθε ημέρα, μόνο με δεδομένα μέχρι εκείνη την ημέρα."""
    n = len(df)
    c, h, l, v = (df[k].to_numpy(float) for k in ("Close", "High", "Low", "Volume"))
    out = pd.DataFrame(index=df.index)

    # --- Dow ---
    k = 5
    hmax = df["High"].rolling(2 * k + 1, center=True).max().to_numpy()
    lmin = df["Low"].rolling(2 * k + 1, center=True).min().to_numpy()
    is_pk, is_tr = h == hmax, l == lmin
    up = np.r_[False, np.diff(c) > 0]
    dn = np.r_[False, np.diff(c) < 0]
    dow = np.zeros(n)
    pk_idx, tr_idx = np.flatnonzero(is_pk), np.flatnonzero(is_tr)
    for i in range(n):
        lo, hi = i - 144, i - k
        p = pk_idx[(pk_idx >= lo) & (pk_idx <= hi)][-2:]
        t = tr_idx[(tr_idx >= lo) & (tr_idx <= hi)][-2:]
        if len(p) < 2 or len(t) < 2:
            continue
        w = slice(max(i - 18, 0), i + 1)
        uv = v[w][up[w]].mean() if up[w].any() else np.nan
        dv = v[w][dn[w]].mean() if dn[w].any() else np.nan
        hh, hl = h[p[1]] > h[p[0]], l[t[1]] > l[t[0]]
        lh, ll = h[p[1]] < h[p[0]], l[t[1]] < l[t[0]]
        if hh and hl:
            dow[i] = 2 if uv > dv else 1
        elif lh and ll:
            dow[i] = -2 if dv > uv else -1
    out["Dow"] = dow

    # --- Κινητοί μέσοι ---
    s50, s200 = df["SMA50"], df["SMA200"]
    cross = (np.sign(s50 - s200).diff() != 0).rolling(10).max().fillna(1).astype(bool)
    bull = (s50 > s200) & (df["Close"] > s200)
    bear = (s50 < s200) & (df["Close"] < s200)
    out["MA"] = np.where(bull, np.where(cross, 2, 1), np.where(bear, np.where(cross, -2, -1), 0))
    out.loc[s200.isna(), "MA"] = 0

    # --- ADX ---
    adx, pdi, mdi = df["ADX"], df["+DI"], df["-DI"]
    strong = adx >= 25
    out["ADX"] = np.where(adx < 20, 0, np.where(pdi > mdi, np.where(strong, 2, 1), np.where(strong, -2, -1)))

    # --- Ichimoku ---
    top = np.maximum(df["SpanA"], df["SpanB"])
    bot = np.minimum(df["SpanA"], df["SpanB"])
    tk = df["Tenkan"] > df["Kijun"]
    ich = np.where(df["Close"] > top, np.where(tk, 2, 1), np.where(df["Close"] < bot, np.where(~tk, -2, -1), 0))
    out["Ichimoku"] = np.where(df["SpanB"].isna(), 0, ich)

    # --- MACD ---
    above = (df["MACD"] > df["MACD_sig"]).astype(int)
    recent = (above.diff() != 0).rolling(3).max().fillna(1).astype(bool)
    out["MACD"] = np.where(above == 1, np.where(recent, 2, 1), np.where(recent, -2, -1))

    # --- RSI ---
    rsi, prev = df["RSI"], df["RSI"].shift(1)
    out["RSI"] = np.select([(prev < 30) & (rsi >= 30), (prev > 70) & (rsi <= 70), rsi < 30, rsi > 70],
                           [2, -2, 1, -1], 0)

    # --- Bollinger ---
    ranging = df["ADX"] < 20
    out["Bollinger"] = np.select([(df["BB_pctB"] < 0) & ranging, (df["BB_pctB"] > 1) & ranging], [1, -1], 0)

    # --- OBV ---
    obv_up = df["OBV"] > df["OBV"].shift(20)
    px_up = df["Close"] > df["Close"].shift(20)
    out["OBV"] = np.select([obv_up & px_up, ~obv_up & ~px_up, obv_up & ~px_up], [1, -1, 2], -2)
    return out


def score_history_fast(df: pd.DataFrame, start: int = WARMUP) -> pd.Series:
    return theory_scores_fast(df).sum(axis=1).iloc[start:].astype(float)
