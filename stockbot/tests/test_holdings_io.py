import sys
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from holdings_io import parse_holdings, read_table


def test_simple_greek_columns_with_decimal_comma():
    raw = "Σύμβολο;Ποσότητα;Μέση τιμή\nOPAP;100;15,20\nETE;50;7,1\n".encode()
    out = parse_holdings(read_table(raw, "x.csv"), default_suffix=".AT")
    assert out.ticker.tolist() == ["ETE.AT", "OPAP.AT"]
    assert out.set_index("ticker").loc["OPAP.AT", "avg_price"] == pytest.approx(15.2)


def test_trading212_style_transactions():
    df = pd.DataFrame({"Action": ["Market buy", "Market buy", "Market sell", "Deposit"],
                       "Ticker": ["AAPL", "AAPL", "AAPL", ""],
                       "No. of shares": [10, 10, 5, None], "Price / share": [100, 200, 250, None]})
    out = parse_holdings(df).set_index("ticker")
    assert out.loc["AAPL", "quantity"] == 15 and out.loc["AAPL", "avg_price"] == pytest.approx(150)


def test_fully_sold_position_dropped_and_missing_columns_error():
    df = pd.DataFrame({"Type": ["BUY", "SELL"], "Symbol": ["X", "X"], "Quantity": [3, 3], "Price": [1, 2]})
    assert parse_holdings(df).empty
    with pytest.raises(ValueError):
        parse_holdings(pd.DataFrame({"foo": [1]}))
