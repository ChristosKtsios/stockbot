"""
Δεδομένα αγορών για την αρχική σελίδα και τη σελίδα ανάλυσης
============================================================
• Τιμές και μεταβολές για δείκτες, κρύπτο, συνάλλαγμα, εμπορεύματα, επιτόκια
• Ενδοημερήσια κεριά (5', 15', 1 ώρα) – μόνο για το διάγραμμα, όχι για την πρόγνωση
• Βασικά στοιχεία εταιρείας και τίτλοι ειδήσεων (Yahoo Finance)
DEMO=1 → τεχνητά δεδομένα (για δοκιμές χωρίς internet).
"""
import os

import numpy as np
import pandas as pd

import analysis as A

GROUPS = {
    "Δείκτες": [("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq"), ("^DJI", "Dow Jones"), ("^STOXX50E", "Euro Stoxx 50"),
                ("^GDAXI", "DAX"), ("^FTSE", "FTSE 100"), ("^FCHI", "CAC 40"), ("GD.AT", "Γενικός Δείκτης Αθηνών"),
                ("^N225", "Nikkei 225")],
    "Κρύπτο": [("BTC-EUR", "Bitcoin"), ("ETH-EUR", "Ethereum"), ("SOL-EUR", "Solana"), ("XRP-EUR", "XRP")],
    "Συνάλλαγμα": [("EURUSD=X", "EUR/USD"), ("EURGBP=X", "EUR/GBP"), ("EURCHF=X", "EUR/CHF"), ("EURJPY=X", "EUR/JPY")],
    "Εμπορεύματα": [("GC=F", "Χρυσός"), ("SI=F", "Ασήμι"), ("CL=F", "Πετρέλαιο WTI"), ("BZ=F", "Πετρέλαιο Brent"),
                    ("NG=F", "Φυσικό αέριο")],
    "Επιτόκια": [("^TNX", "Ομόλογο ΗΠΑ 10ετές (%)"), ("^IRX", "Έντοκα ΗΠΑ 3μηνα (%)")],
}

# Διάστημα διαγράμματος → (διάστημα Yahoo, ιστορικό). None = ημερήσια από τα κύρια δεδομένα.
INTERVALS = {"5 λεπτά": ("5m", "5d"), "15 λεπτά": ("15m", "1mo"), "1 ώρα": ("60m", "3mo"),
             "Ημέρα": None, "Εβδομάδα": "W", "Μήνας": "ME"}

DEMO = lambda: os.getenv("DEMO") == "1"


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df


def download(symbols: list[str], period: str = "3mo", interval: str = "1d") -> dict[str, pd.DataFrame]:
    symbols = list(dict.fromkeys(symbols))
    if DEMO():
        import crypto
        return {s: A.demo_prices(abs(hash(s)) % 10_000, 70, crypto.is_crypto(s)) for s in symbols}
    import yfinance as yf
    raw = yf.download(symbols, period=period, interval=interval, auto_adjust=True, progress=False,
                      group_by="ticker", threads=True)
    out = {}
    for s in symbols:
        try:
            d = raw[s] if isinstance(raw.columns, pd.MultiIndex) else raw
            d = _clean(d.copy())
            if len(d) >= 2:
                out[s] = d
        except Exception:
            continue
    return out


def quote_table(data: dict[str, pd.DataFrame], names: dict[str, str] | None = None) -> pd.DataFrame:
    """Τελευταία τιμή, μεταβολή ημέρας/μήνα και μικρό διάγραμμα 30 ημερών για κάθε σύμβολο."""
    rows = []
    for s, d in data.items():
        c = d.Close.dropna()
        if len(c) < 2:
            continue
        last, prev = float(c.iloc[-1]), float(c.iloc[-2])
        m = float(c.iloc[-22]) if len(c) > 22 else float(c.iloc[0])
        rows.append({"Σύμβολο": s, "Όνομα": (names or {}).get(s, s), "Τιμή": last, "Μεταβολή": last - prev,
                     "Μεταβολή %": last / prev - 1, "1 μήνας %": last / m - 1,
                     "Υψηλό ημέρας": float(d.High.iloc[-1]), "Χαμηλό ημέρας": float(d.Low.iloc[-1]),
                     "Τελ. 30 ημέρες": c.tail(30).round(4).tolist(), "Ημερομηνία": c.index[-1].strftime("%d/%m")})
    return pd.DataFrame(rows)


def movers(data: dict[str, pd.DataFrame], n: int = 5) -> dict[str, pd.DataFrame]:
    """Μεγαλύτερα κέρδη / απώλειες ημέρας και πιο ενεργές (τζίρος) από μια λίστα μετοχών."""
    q = quote_table(data)
    if q.empty:
        return {}
    q["Τζίρος"] = [float(data[s].Close.iloc[-1] * data[s].Volume.iloc[-1]) for s in q["Σύμβολο"]]
    return {"Κερδισμένες": q.nlargest(n, "Μεταβολή %"), "Χαμένες": q.nsmallest(n, "Μεταβολή %"),
            "Πιο ενεργές": q.nlargest(n, "Τζίρος")}


def intraday(ticker: str, label: str) -> pd.DataFrame:
    """Ενδοημερήσια κεριά για το διάγραμμα (το σημερινό κερί μπορεί να είναι μισό – είναι ζωντανό)."""
    interval, period = INTERVALS[label]
    if DEMO():
        mins = {"5m": 5, "15m": 15, "60m": 60}[interval]
        d = A.demo_prices(abs(hash(ticker)) % 1000, 300)
        d.index = pd.date_range(end=pd.Timestamp.now().floor("min"), periods=len(d), freq=f"{mins}min")
        return d
    import yfinance as yf
    df = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
    if df.empty:
        raise ValueError(f"Δεν υπάρχουν ενδοημερήσια δεδομένα για {ticker}.")
    return _clean(df)


def key_stats(ticker: str, df: pd.DataFrame) -> dict:
    """Βασικά στοιχεία: όσα υπολογίζονται από τις τιμές + θεμελιώδη από το Yahoo (αν υπάρχουν)."""
    c = df.Close
    last = float(c.iloc[-1])
    y = c[c.index >= c.index[-1] - pd.Timedelta(days=365)]
    ytd = c[c.index.year == c.index[-1].year]

    def perf(days):
        s = c[c.index >= c.index[-1] - pd.Timedelta(days=days)]
        return last / float(s.iloc[0]) - 1 if len(s) > 1 else np.nan

    out = {
        "Εύρος ημέρας": (float(df.Low.iloc[-1]), float(df.High.iloc[-1])),
        "Εύρος 52 εβδ.": (float(df.Low.loc[y.index].min()), float(df.High.loc[y.index].max())),
        "Προηγ. κλείσιμο": float(c.iloc[-2]) if len(c) > 1 else np.nan,
        "Όγκος": float(df.Volume.iloc[-1]),
        "Μέσος όγκος (3μ)": float(df.Volume.tail(63).mean()),
        "Απόδοση": {"1 εβδ.": perf(7), "1 μήνας": perf(30), "3 μήνες": perf(91), "Από αρχή έτους":
                    last / float(ytd.iloc[0]) - 1 if len(ytd) > 1 else np.nan, "1 έτος": perf(365),
                    "3 έτη": perf(3 * 365)},
    }
    if DEMO():
        out["Θεμελιώδη"] = {"Τύπος": "ETF" if ticker.upper().startswith(("VWCE", "SPY", "IWDA")) else "EQUITY"}
        return out
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info or {}
        fund = {
            "Κεφαλαιοποίηση": info.get("marketCap"), "P/E": info.get("trailingPE"),
            "Εκτιμώμενο P/E": info.get("forwardPE"), "Κέρδη/μετοχή (EPS)": info.get("trailingEps"),
            "Μερισματική απόδοση": info.get("dividendYield"), "Beta": info.get("beta"),
            "Κλάδος": info.get("sector") or info.get("category"), "Βιομηχανία": info.get("industry"),
            "Νόμισμα": info.get("currency"), "Περιγραφή": info.get("longBusinessSummary"),
            "Ιστοσελίδα": info.get("website"), "Τύπος": info.get("quoteType"),
        }
        out["Θεμελιώδη"] = {k: v for k, v in fund.items() if v not in (None, "", "Infinity")}
    except Exception:
        pass
    return out


def news(ticker: str, n: int = 8) -> list[dict]:
    """Τίτλοι ειδήσεων με σύνδεσμο προς την πηγή (Yahoo Finance)."""
    if DEMO():
        return []
    try:
        import yfinance as yf
        items = yf.Ticker(ticker).news or []
    except Exception:
        return []
    out = []
    for it in items:
        c = it.get("content", it)
        url = (c.get("canonicalUrl") or {}).get("url") or (c.get("clickThroughUrl") or {}).get("url") or c.get("link")
        title = c.get("title")
        if not (title and url):
            continue
        prov = (c.get("provider") or {}).get("displayName") or c.get("publisher") or ""
        when = c.get("pubDate") or c.get("providerPublishTime")
        try:
            when = pd.Timestamp(when, unit="s") if isinstance(when, (int, float)) else pd.Timestamp(when)
        except Exception:
            when = None
        out.append(dict(title=title, url=url, source=prov, when=when))
        if len(out) >= n:
            break
    return out


def fmt_big(x) -> str:
    """1.234.000.000 → 1,23 δισ."""
    if x is None or not np.isfinite(x):
        return "–"
    for div, unit in ((1e12, " τρισ."), (1e9, " δισ."), (1e6, " εκ."), (1e3, " χιλ.")):
        if abs(x) >= div:
            return f"{x / div:,.2f}{unit}"
    return f"{x:,.0f}"


def calendar_info(ticker: str) -> dict:
    """Επόμενα αποτελέσματα, μέρισμα (ημερομηνία αποκοπής, ποσό, απόδοση) για μία μετοχή."""
    if DEMO():
        rng = np.random.default_rng(abs(hash(ticker)) % 10_000)
        today = pd.Timestamp.today().normalize()
        return {"Σύμβολο": ticker, "Αποτελέσματα": today + pd.Timedelta(days=int(rng.integers(1, 80))),
                "Εκτίμηση EPS": round(float(rng.uniform(0.5, 4)), 2),
                "Αποκοπή μερίσματος": today + pd.Timedelta(days=int(rng.integers(1, 120))),
                "Τελευταίο μέρισμα": round(float(rng.uniform(0.1, 1.5)), 2),
                "Μερισματική απόδοση": float(rng.uniform(0, 0.05))}
    import yfinance as yf
    out = {"Σύμβολο": ticker}
    try:
        tk = yf.Ticker(ticker)
        cal = tk.calendar or {}
        ed = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if ed:
            out["Αποτελέσματα"] = pd.Timestamp(ed[0])
        if isinstance(cal, dict):
            if cal.get("Earnings Average") is not None:
                out["Εκτίμηση EPS"] = cal.get("Earnings Average")
            if cal.get("Ex-Dividend Date"):
                out["Αποκοπή μερίσματος"] = pd.Timestamp(cal["Ex-Dividend Date"])
        dv = tk.dividends
        if dv is not None and len(dv):
            out["Τελευταίο μέρισμα"] = float(dv.iloc[-1])
            last_year = dv[dv.index >= dv.index[-1] - pd.Timedelta(days=365)].sum()
            px = tk.fast_info.get("lastPrice") if hasattr(tk.fast_info, "get") else None
            if px:
                out["Μερισματική απόδοση"] = float(last_year) / float(px)
    except Exception:
        pass
    return out


def fx_rate(base: str, quote: str, period: str = "1y") -> pd.DataFrame:
    """Ιστορικό ισοτιμίας base→quote (π.χ. EUR→USD)."""
    if base == quote:
        idx = pd.bdate_range(end=pd.Timestamp.today(), periods=5)
        return pd.DataFrame({c: 1.0 for c in ["Open", "High", "Low", "Close", "Volume"]}, index=idx)
    sym = f"{base}{quote}=X"
    return download([sym], period=period).get(sym)
