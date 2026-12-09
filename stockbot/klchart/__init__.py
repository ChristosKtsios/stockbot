"""
«Τεχν. Ανάλυση»: διάγραμμα KLineChart Pro (ανοιχτός κώδικας, Apache-2.0) στα ελληνικά, με όλα τα εργαλεία
σχεδίασης (Fibonacci, Gann, κύματα Elliott, ABCD/XABCD, κανάλια, μαγνήτης…) και 26 δείκτες.
Κάθε σχέδιο σώζεται στη βάση (db.save_drawings με σύμβολο «<TICKER>#TA»), με ιστορικό εκδόσεων.
"""
from pathlib import Path

import pandas as pd
import streamlit.components.v1 as components

_component = components.declare_component("klchart", path=str(Path(__file__).parent / "frontend"))
SUFFIX = "#TA"


def key_for(ticker: str) -> str:
    return ticker.upper() + SUFFIX


def chart(df: pd.DataFrame, ticker: str, name: str, exchange: str, currency: str, saved: list, key: str):
    """Επιστρέφει {'overlays': [...], 'seq': ...} όταν ο χρήστης σχεδιάσει, μετακινήσει ή σβήσει κάτι."""
    d = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    idx = pd.DatetimeIndex(d.index)
    idx = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    ts = [int(x) for x in (idx - pd.Timestamp(0)) // pd.Timedelta(milliseconds=1)]     # ms, όποια κι αν είναι η ακρίβεια
    bars = [[t, round(float(o), 6), round(float(h), 6), round(float(lo), 6), round(float(c), 6), float(v or 0)]
            for t, o, h, lo, c, v in zip(ts, d.Open, d.High, d.Low, d.Close, d.Volume.fillna(0))]
    last = float(d.Close.iloc[-1]) if len(d) else 1
    prec = 6 if last < 1 else 4 if last < 10 else 2
    return _component(bars=bars, symbol=ticker.upper().removesuffix(".AT"), name=name, exchange=exchange,
                      currency=currency, precision=prec, saved=saved or [], key=key, default=None)
