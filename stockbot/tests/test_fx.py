import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fx, fees as Fe


def test_currency_detection_and_subunits():
    assert fx.currency_of("AAPL") == "USD" and fx.currency_of("OPAP.AT") == "EUR"
    assert fx.currency_of("HSBA.L") == "GBp" and fx.base("GBp") == ("GBP", 100)
    assert fx.currency_of("TEVA.TA") == "ILA" and fx.currency_of("NPN.JO") == "ZAc"
    assert fx.currency_of("6488.TWO") == "TWD"


def test_to_eur_handles_pence():
    rates = {"EUR": 1.0, "GBP": 1.2, "USD": 0.9}
    assert fx.to_eur(1000, "GBp", rates) == pytest.approx(12.0)      # 1000 πένες = 10£ = 12€
    assert fx.to_eur(100, "USD", rates) == pytest.approx(90.0)


def test_fee_market_by_currency():
    assert Fe.market_of("HSBA.L") == "other" and Fe.market_of("ASML.AS") == "eu"
    assert Fe.market_of("SHOP.TO") == "other" and Fe.market_of("OPAP.AT") == "athex"
