"""Δείκτες για τα διαγράμματα: RSI, Stochastic RSI, μετατροπή σε εβδομαδιαία/μηνιαία κεριά."""
import numpy as np
import pandas as pd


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


def resample(d: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Ημερήσια → εβδομαδιαία ('W') ή μηνιαία ('ME') κεριά."""
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    return d[list(agg)].resample(rule).agg(agg).dropna(subset=["Close"])
