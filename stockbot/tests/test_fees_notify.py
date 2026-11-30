import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fees as Fe


def test_athex_sell_includes_tax_and_exchange_fees():
    b = Fe.BY_KEY["eurobank"]
    buy = Fe.trade_cost(b, "athex", 10_000, "buy")
    sell = Fe.trade_cost(b, "athex", 10_000, "sell")
    assert buy["tax"] == 0 and sell["tax"] == pytest.approx(10.0)
    assert buy["commission"] == pytest.approx(100.0)               # 1%
    assert buy["exchange"] == pytest.approx(10_000 * 0.000325 + 0.56)


def test_minimums_and_unavailable_markets():
    assert Fe.trade_cost(Fe.BY_KEY["eurobank"], "athex", 100, "buy")["commission"] == pytest.approx(5.87)
    assert Fe.trade_cost(Fe.BY_KEY["trading212"], "athex", 1000) is None
    assert Fe.trade_cost(Fe.BY_KEY["trading212"], "eu", 1000)["total"] == 0
    assert Fe.trade_cost(Fe.BY_KEY["trading212"], "us", 1000)["fx"] == pytest.approx(1.5)


def test_xtb_monthly_limit():
    x = Fe.BY_KEY["xtb"]
    assert Fe.trade_cost(x, "eu", 50_000, monthly_turnover=0)["commission"] == 0
    assert Fe.trade_cost(x, "eu", 50_000, monthly_turnover=80_000)["commission"] == pytest.approx(60.0)


def test_compare_sorted_and_custom():
    c = Fe.custom_broker(0.001, 2, 0, 0.002)
    rows = Fe.compare("us", 2000, extra=[c])
    av = [r for r in rows if r["available"]]
    assert all(av[i]["annual"] <= av[i + 1]["annual"] for i in range(len(av) - 1))
    assert any(r["key"] == "custom" for r in rows)
    assert Fe.market_of("OPAP.AT") == "athex" and Fe.market_of("AAPL") == "us" and Fe.market_of("SAP.DE") == "eu"
    assert Fe.market_of("7203.T") == "other"


def test_notify_without_channels_returns_empty(monkeypatch):
    import notify
    assert notify.send_all({"ntfy_topic": "", "telegram_chat_id": ""}, "t", "x") == []
    calls = {}
    class R: ok = True
    monkeypatch.setattr(notify.requests, "post", lambda url, **k: calls.setdefault("url", url) and R())
    assert notify.send_ntfy("my-topic-123", "Τίτλος", "μήνυμα") is True
    assert calls["url"].endswith("/my-topic-123")
