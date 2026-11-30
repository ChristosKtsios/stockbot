"""Έλεγχοι για τις 39 θεωρίες και τη μηχανή πρόγνωσης."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analysis as A
import forecast as F
import theories as T


@pytest.fixture(scope="module")
def d():
    return A.demo_prices(seed=3, n=1300)


def test_all_theories_no_lookahead(d):
    full = T.compute_all(d)
    part = T.compute_all(d.iloc[:900])
    for k in full.columns:
        a, b = full[k].iloc[600:900], part[k].iloc[600:900]
        assert (a == b).all(), f"look-ahead στη θεωρία {k}"


def test_scores_bounded(d):
    S = T.compute_all(d)
    assert S.abs().max().max() <= 2 and not S.isna().any().any()


def test_evidence_for_every_theory():
    assert set(F.EVIDENCE) == {t.key for t in T.CATALOG}


def test_forecast_sane(d):
    fc = F.forecast(d)
    assert fc["range95"][0] < fc["range68"][0] < fc["price"] < fc["range68"][1] < fc["range95"][1]
    assert 0 <= fc["exposure"] <= 1 and 0 < fc["drop_risk"] < 1
    assert fc["n_theories"] == len(T.CATALOG)


def test_exposure_band_limits_trading(d):
    e = F.target_exposure(d.Close, 0.2)
    assert (e.diff().abs() > 0).sum() < len(e) / 5
    assert e.between(0, 1).all()


def test_range_calibration_on_random_walk():
    rng = np.random.default_rng(5)
    hits68 = hits95 = n = 0
    for _ in range(20):
        r = rng.normal(0, 0.015, 800)
        c = pd.Series(100 * np.exp(np.cumsum(r)), index=pd.bdate_range("2010-01-01", periods=800))
        vol = F.ewma_vol(c)
        s = vol * np.sqrt(20 / 252)
        fwd = np.log(c.shift(-20) / c)
        m = fwd.notna() & (np.arange(800) > 100)
        z = (fwd[m].abs() / s[m])
        hits68 += (z < F.K68).sum(); hits95 += (z < F.K95).sum(); n += m.sum()
    assert 0.60 < hits68 / n < 0.76 and 0.92 < hits95 / n < 0.99
