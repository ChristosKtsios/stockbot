import importlib
import os
import sys
from pathlib import Path


import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analysis as A
import ranking as K


@pytest.fixture(scope="module")
def data():
    return {f"S{i}": A.demo_prices(seed=i, n=600) for i in range(9)}


def test_rank_categories_and_order(data):
    R = K.rank(data)
    assert len(R) == 9 and R.momentum_pct.between(0, 1).all()
    picks = R[R.category == "⭐ Πρόταση"]
    assert (picks.drop_risk < K.MAX_RISK).all() and (picks.momentum_pct >= 2 / 3).all()


def test_portfolio_risk_consistency(data):
    pr = K.portfolio_risk(data, {"S0": 1000, "S1": 1000, "S2": 2000})
    assert abs(sum(pr["weights"].values()) - 1) < 1e-9
    assert abs(sum(pr["risk_contrib"].values()) - 1) < 1e-6
    assert pr["range95"][0] < pr["total"] < pr["range95"][1]
    assert pr["diversification"] >= 1 - 1e-9


def test_alert_dedupe_and_settings(tmp_path):
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_path}/a.db"
    import db
    importlib.reload(db)
    u = db.create_local_user("z@z.com", "password1")
    db.set_setting(u, "telegram_chat_id", "42")
    assert db.users_with_setting("telegram_chat_id") == [(u, "42")]
    assert db.mark_alert(u, "AAPL", "2026-11-27") is True
    assert db.mark_alert(u, "AAPL", "2026-11-27") is False
    db.set_setting(u, "telegram_chat_id", "")
    assert db.users_with_setting("telegram_chat_id") == []
