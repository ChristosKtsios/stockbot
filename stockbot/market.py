"""Ενδοημερήσια κεριά (5', 15', 1 ώρα) για το διάγραμμα. DEMO=1 → τεχνητά δεδομένα."""
import os

import numpy as np
import pandas as pd

import analysis as A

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


def fmt_big(x) -> str:
    """1.234.000.000 → 1,23 δισ."""
    if x is None or not np.isfinite(x):
        return "–"
    for div, unit in ((1e12, " τρισ."), (1e9, " δισ."), (1e6, " εκ."), (1e3, " χιλ.")):
        if abs(x) >= div:
            return f"{x / div:,.2f}{unit}"
    return f"{x:,.0f}"
