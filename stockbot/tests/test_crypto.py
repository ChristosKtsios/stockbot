"""Κρυπτονομίσματα: σύμβολα, νόμισμα, 365 ημέρες, κανόνες θέσης, προμήθειες."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analysis as A
import crypto as CR
import exchanges
import fees as Fe
import forecast as F
import fx


def test_symbols_currency_market():
    assert CR.is_crypto("BTC-EUR") and CR.is_crypto("eth-usd") and not CR.is_crypto("AAPL")
    assert not CR.is_crypto("BRK-B") and not CR.is_crypto("NOVO-B.CO")
    assert fx.currency_of("BTC-EUR") == "EUR" and fx.currency_of("ETH-USD") == "USD"
    assert Fe.market_of("BTC-EUR") == "crypto"
    assert exchanges.exchange_of("BTC-EUR") is exchanges.CRYPTO
    assert CR.tested("BTC-EUR") and not CR.tested("DOGE-EUR")


def test_unfinished_bar_always_dropped_today():
    d = A.demo_prices(1, 300, crypto=True)
    assert d.index[-1].date() == pd.Timestamp.today().date()
    assert len(A.drop_unfinished_bar(d, "BTC-EUR")) == len(d) - 1


def test_crypto_forecast_uses_365_and_trend():
    d = A.demo_prices(3, 900, crypto=True)
    assert F.ann_days(d.index) == 365 and F.ann_days(A.demo_prices(3, 900).index) == 252
    fc = F.forecast(d)
    assert fc["crypto"] and fc["vol_model"].startswith("EWMA") and fc["range_q"] == CR.RANGE_Q
    e = F.target_exposure(d.Close, 0.2)
    below = d.Close < d.Close.rolling(200, min_periods=100).mean()
    assert (e[below.iloc[150:].index][below.iloc[150:]] == 0).all()       # κάτω από ΚΜΟ200 → 0%
    lo, hi = fc["range95"]
    assert lo < fc["price"] < hi and hi / fc["price"] - 1 > 1 - lo / fc["price"]   # ασύμμετρο προς τα πάνω


def test_no_lookahead_crypto():
    d = A.demo_prices(5, 700, crypto=True)
    full = F.target_exposure(d.Close, 0.2)
    part = F.target_exposure(d.Close.iloc[:500], 0.2)
    assert np.allclose(full.iloc[:500].values, part.values)


def test_crypto_fees():
    rx = Fe.BY_KEY["revolut_x"]
    assert abs(Fe.trade_cost(rx, "crypto", 1000)["total"] - 0.9) < 1e-9
    std = Fe.BY_KEY["revolut_standard"]
    assert abs(Fe.trade_cost(std, "crypto", 100)["total"] - 1.49) < 1e-9
    assert Fe.trade_cost(Fe.BY_KEY["ibkr"], "crypto", 100) is None
    ac = Fe.annual_cost_trades(std, 12, 100, "crypto")          # οι δωρεάν συναλλαγές μετοχών δεν μετράνε
    assert ac["paid_trades"] == 12
