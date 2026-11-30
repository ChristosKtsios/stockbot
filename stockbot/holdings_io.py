"""Εισαγωγή θέσεων από αρχείο CSV/Excel χρηματιστηριακής (γενική μορφή, Trading 212, IBKR κ.ά.)."""
import io
import re

import pandas as pd

ALIASES = {
    "ticker": ["ticker", "symbol", "σύμβολο", "συμβολο", "μετοχή", "μετοχη", "κωδικός", "κωδικος", "instrument",
               "financial instrument", "τίτλος", "τιτλος"],
    "quantity": ["quantity", "qty", "shares", "no. of shares", "position", "ποσότητα", "ποσοτητα", "τεμάχια",
                 "τεμαχια", "units", "τεμ."],
    "price": ["avg_price", "average price", "avg price", "price / share", "price", "cost price", "τιμή", "τιμη",
              "μέση τιμή", "μεση τιμη", "τιμή κτήσης", "τιμη κτησης", "average cost", "avg cost"],
    "action": ["action", "type", "side", "buy/sell", "ενέργεια", "ενεργεια", "πράξη", "πραξη"],
    "date": ["date", "time", "trade date", "ημερομηνία", "ημερομηνια"],
}


def _num(x):
    if pd.isna(x):
        return float("nan")
    s = str(x).strip().replace(" ", "").replace(" ", "")
    s = re.sub(r"[^\d,.\-]", "", s)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def _find(cols, key):
    low = {c.lower().strip(): c for c in cols}
    for a in ALIASES[key]:
        if a in low:
            return low[a]
    for a in ALIASES[key]:
        for lc, c in low.items():
            if a in lc:
                return c
    return None


def read_table(raw: bytes, filename: str = "") -> pd.DataFrame:
    if filename.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    text = raw.decode("utf-8-sig", errors="replace")
    sep = ";" if text.count(";") > text.count(",") else ","
    return pd.read_csv(io.StringIO(text), sep=sep)


def parse_holdings(df: pd.DataFrame, default_suffix: str = "") -> pd.DataFrame:
    """Επιστρέφει πίνακα ticker, quantity, avg_price (καθαρές θέσεις)."""
    tcol, qcol, pcol = _find(df.columns, "ticker"), _find(df.columns, "quantity"), _find(df.columns, "price")
    acol = _find(df.columns, "action")
    if not (tcol and qcol and pcol):
        missing = [n for n, c in (("σύμβολο", tcol), ("ποσότητα", qcol), ("τιμή", pcol)) if not c]
        raise ValueError("Δεν βρέθηκαν οι στήλες: " + ", ".join(missing) +
                         ". Χρειάζονται στήλες για σύμβολο, ποσότητα και τιμή.")
    d = pd.DataFrame({"ticker": df[tcol].astype(str).str.strip().str.upper(),
                      "q": df[qcol].map(_num), "p": df[pcol].map(_num)})
    if acol:  # αρχείο συναλλαγών: αγορές (+) και πωλήσεις (−)
        act = df[acol].astype(str).str.lower()
        sell = act.str.contains("sell|πώλ|πωλ")
        buy = act.str.contains("buy|αγορ")
        d = d[sell | buy].copy()
        d.loc[sell[d.index], "q"] = -d.loc[sell[d.index], "q"].abs()
    d = d.dropna()
    d = d[(d.ticker != "") & (d.ticker != "NAN")]
    rows = []
    for t, g in d.groupby("ticker", sort=True):
        buys = g[g.q > 0]
        qty = g.q.sum()
        if qty <= 1e-9:
            continue
        avg = (buys.q * buys.p).sum() / buys.q.sum() if len(buys) else g.p.iloc[-1]
        if default_suffix and "." not in t:
            t = t + default_suffix
        rows.append(dict(ticker=t, quantity=round(float(qty), 6), avg_price=round(float(avg), 6)))
    return pd.DataFrame(rows, columns=["ticker", "quantity", "avg_price"])
