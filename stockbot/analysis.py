"""Δεδομένα τιμών: λήψη ημερήσιων τιμών, όνομα εταιρείας, αναζήτηση συμβόλου (Yahoo Finance).
DEMO=1 → τεχνητά δεδομένα για δοκιμές χωρίς internet."""
import os

import numpy as np
import pandas as pd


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


def fetch_prices(ticker: str, period: str = "10y") -> pd.DataFrame:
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


def get_data(ticker: str, period: str = "10y"):
    """Επιστρέφει (ημερήσιες τιμές OHLCV, όνομα εταιρείας)."""
    if os.getenv("DEMO") == "1":
        import crypto
        seed = abs(hash(ticker)) % 1000
        return demo_prices(seed, int(os.getenv("DEMO_DAYS", "750")), crypto.is_crypto(ticker)), f"{ticker} (demo)"
    return fetch_prices(ticker, period), company_name(ticker)
