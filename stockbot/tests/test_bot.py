"""Αυτόματοι έλεγχοι ορθότητας.  Τρέξε:  pip install pytest ta && pytest -q"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analysis as A


@pytest.fixture(scope="module")
def df():
    return A.add_indicators(A.demo_prices(seed=7, n=900))


def test_indicators_match_ta_library(df):
    ta = pytest.importorskip("ta")
    h, l, c, v = df.High, df.Low, df.Close, df.Volume
    ref = {
        "RSI": ta.momentum.RSIIndicator(c, 14).rsi(),
        "MACD": ta.trend.MACD(c).macd(),
        "MACD_sig": ta.trend.MACD(c).macd_signal(),
        "BB_up": ta.volatility.BollingerBands(c, 20, 2).bollinger_hband(),
        "BB_low": ta.volatility.BollingerBands(c, 20, 2).bollinger_lband(),
        "ADX": ta.trend.ADXIndicator(h, l, c, 14).adx(),
        "+DI": ta.trend.ADXIndicator(h, l, c, 14).adx_pos(),
        "-DI": ta.trend.ADXIndicator(h, l, c, 14).adx_neg(),
        "ATR": ta.volatility.AverageTrueRange(h, l, c, 14).average_true_range(),
        "Tenkan": ta.trend.IchimokuIndicator(h, l, 9, 26, 52).ichimoku_conversion_line(),
        "Kijun": ta.trend.IchimokuIndicator(h, l, 9, 26, 52).ichimoku_base_line(),
    }
    for name, r in ref.items():
        np.testing.assert_allclose(df[name].iloc[-400:], r.iloc[-400:], rtol=1e-9, err_msg=name)
    obv = ta.volume.OnBalanceVolumeIndicator(c, v).on_balance_volume()
    np.testing.assert_allclose(df.OBV.diff().iloc[-400:], obv.diff().iloc[-400:])


def test_fast_scores_equal_slow(df):
    slow = A.score_history(df.iloc[-600:])
    fast = A.score_history_fast(df.iloc[-600:])
    pd.testing.assert_series_equal(slow, fast, check_names=False)


def test_no_lookahead(df):
    """Η τιμή του σκορ μιας μέρας δεν πρέπει να αλλάζει όταν προστίθενται μελλοντικές μέρες."""
    full = A.score_history_fast(df)
    cut = A.add_indicators(df[["Open", "High", "Low", "Close", "Volume"]].iloc[:700])
    part = A.score_history_fast(cut)
    pd.testing.assert_series_equal(full.loc[part.index], part, check_names=False)


def test_random_walk_has_no_magic_edge():
    """Σε τυχαίες τιμές κανένας αλγόριθμος δεν πρέπει να «κερδίζει» συστηματικά."""
    sharpes = []
    for seed in range(12):
        rng = np.random.default_rng(1000 + seed)
        r = rng.normal(0, 0.015, 1500)
        c = 100 * np.exp(np.cumsum(r))
        sp = np.abs(rng.normal(0, 0.01, 1500))
        d = pd.DataFrame({"Open": c, "High": c * (1 + sp), "Low": c * (1 - sp), "Close": c,
                          "Volume": rng.integers(1e5, 1e6, 1500)},
                         index=pd.bdate_range("2015-01-01", periods=1500))
        sharpes.append(A.backtest(A.add_indicators(d))["sharpe"])
    assert abs(np.mean(sharpes)) < 0.35


def test_backtest_costs_reduce_returns(df):
    a = A.backtest(df, cost=0.0)["strategy"]
    b = A.backtest(df, cost=0.01)["strategy"]
    assert b < a


def test_unfinished_bar_removed():
    today = pd.Timestamp.now(tz="America/New_York").normalize().tz_localize(None)
    d = pd.DataFrame({"Close": [1.0, 2.0]}, index=[today - pd.Timedelta(days=1), today])
    out = A.drop_unfinished_bar(d, "AAPL")
    now = pd.Timestamp.now(tz="America/New_York")
    assert len(out) == (2 if now.hour * 60 + now.minute >= 16 * 60 + 15 else 1)
