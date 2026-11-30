"""Φόρτωση όλων των πραγματικών δεδομένων που βρέθηκαν (προσαρμοσμένα για splits/μερίσματα)."""
import io, zipfile, glob, os
import numpy as np, pandas as pd

import os
R = os.getenv("R", os.path.expanduser("~/stockbot_data"))
PUB = "AAPL ACN ADBE CRM DELL GOOG INTU LRCX META MSFT NFLX NVDA QCOM RMD SAP TSLA TSM UBER".split()
LEAN = "aig bac ibm spy iwm eem uso bno".split()
STARTS = {"EEM_L": "2003-04-14", "USO_L": "2006-04-11", "BNO_L": "2010-06-03"}  # πριν: άλλος τίτλος με το ίδιο σύμβολο
COLS = ["Open", "High", "Low", "Close", "Volume"]


def _clean(d):
    d = d[COLS].astype(float).dropna()
    d = d[(d.Close > 0) & (d.High >= d.Low) & (d.Low > 0)]
    d = d[~d.index.duplicated()].sort_index()
    return d


def pub(t):
    d = pd.read_csv(f"{R}/realdata/{t}.csv", parse_dates=["date"], index_col="date")
    d.columns = [c.capitalize() for c in d.columns]
    return _clean(d)


def lean(t):
    base = f"{R}/data_src/lean/Data/equity/usa"
    with zipfile.ZipFile(f"{base}/daily/{t}.zip") as z:
        raw = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None,
                          names=["dt", "Open", "High", "Low", "Close", "Volume"])
    raw.index = pd.to_datetime(raw.dt.str[:8])
    f = pd.read_csv(f"{base}/factor_files/{t}.csv", header=None, names=["d", "pf", "sf", "ref"])
    f.index = pd.to_datetime(f.d.astype(str))
    # για κάθε ημέρα: ο πρώτος συντελεστής με ημερομηνία >= ημέρα
    pos = np.searchsorted(f.index.values, raw.index.values, side="left")
    pos = np.clip(pos, 0, len(f) - 1)
    pf, sf = f.pf.values[pos], f.sf.values[pos]
    for c in ["Open", "High", "Low", "Close"]:
        raw[c] = raw[c] / 10000 * pf * sf
    raw["Volume"] = raw["Volume"] / sf
    return _clean(raw)


def bt(name):
    d = pd.read_csv(f"{R}/data_src/bt/datas/{name}", parse_dates=["Date"], index_col="Date")
    k = d["Adj Close"] / d["Close"]
    for c in ["Open", "High", "Low", "Close"]:
        d[c] = d[c] * k
    return _clean(d)


def spx():
    d = pd.read_csv(f"{R}/realdata/SPX.csv", parse_dates=["Date"], index_col="Date")
    return _clean(d[d.index >= "1990-01-01"])


def load_all(min_start="1995-01-01"):
    out = {}
    for t in PUB:
        out[t] = pub(t)
    for t in LEAN:
        out[t.upper() + "_L"] = lean(t)
    out["YHOO"] = bt("yhoo-1996-2015.txt")
    out["ORCL"] = bt("orcl-1995-2014.txt")
    out["SPX"] = spx()
    return {k: v[v.index >= max(min_start, STARTS.get(k, min_start))] for k, v in out.items()}


if __name__ == "__main__":
    D = load_all()
    for k, v in D.items():
        tot = v.Close.iloc[-1] / v.Close.iloc[0] - 1
        mdd = (v.Close / v.Close.cummax() - 1).min()
        print(f"{k:<7} {v.index[0].date()} → {v.index[-1].date()}  {len(v):5d} ημέρες  συνολικά {tot:+9.0%}  μέγ.πτώση {mdd:.0%}")
