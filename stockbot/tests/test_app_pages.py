"""Ανοίγει κάθε σελίδα της ιστοσελίδας (δοκιμαστικά δεδομένα) και ελέγχει ότι δεν υπάρχουν σφάλματα."""
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
st_testing = pytest.importorskip("streamlit.testing.v1")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    os.environ["DEMO"] = "1"
    os.environ["DEMO_DAYS"] = "1500"
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_path_factory.mktemp('db')}/app.db"
    import db
    importlib.reload(db)
    db._engine = None
    u = db.create_local_user("test@example.com", "Secret123!", "test")
    for t, q, p in [("AAPL", 10, 150.0), ("OPAP.AT", 100, 14.0), ("HSBA.L", 50, 700.0)]:
        db.add_holding(u, t, q, p)
    db.add_watch(u, "MSFT")
    cwd = os.getcwd()
    os.chdir(ROOT)
    at = st_testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=300).run()
    at.text_input[0].set_value("test@example.com")
    at.text_input[1].set_value("Secret123!")
    at.button[0].click().run()
    yield at
    os.chdir(cwd)


def ok(at):
    assert not at.exception, [e.value for e in at.exception]


PAGES = ["views/markets.py", "views/watchlist.py", "views/calendars.py", "views/tools.py", "views/analyze.py", "views/holdings.py", "views/model_portfolio.py", "views/ideas.py", "views/portfolio.py",
         "views/fees_page.py", "views/accuracy.py", "views/guide.py", "views/account.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_opens(app, page):
    app.switch_page(page).run()
    ok(app)


def test_analysis_flow(app):
    app.switch_page("views/analyze.py").run()
    app.text_input[0].set_value("OPAP.AT").run()
    ok(app)
    labels = [m.label for m in app.metric]
    assert "Προτεινόμενη θέση" in labels and "Εύρος 68%" in labels


def test_holdings_in_euro(app):
    app.switch_page("views/holdings.py").run()
    ok(app)
    total = next(m.value for m in app.metric if m.label == "Αξία χαρτοφυλακίου")
    assert total.endswith("€")


def test_model_portfolio_core_split(app):
    app.switch_page("views/model_portfolio.py").run()
    ok(app)
    assert any("140.00 €" in s.value for s in app.success)        # 70% των 200€ στο ETF
    app.radio[0].set_value("0% ETF (μόνο κανόνες)").run()
    ok(app)
    assert not app.success


def test_crypto_analysis_and_portfolio(app):
    app.switch_page("views/analyze.py").run()
    app.text_input[0].set_value("BTC").run()
    ok(app)
    assert any("Κρυπτονόμισμα" in i.value for i in app.info)
    app.switch_page("views/model_portfolio.py").run()
    app.radio[1].set_value("5% κρύπτο (BTC/ETH)").run()
    ok(app)
    assert any("Κρύπτο" in h.value for h in app.subheader)


def test_markets_home(app):
    app.switch_page("views/markets.py").run()
    ok(app)
    assert any("Αγορές" in t.value for t in app.title)
    assert len(app.metric) >= 5


def test_analysis_tabs_and_chart_options(app):
    app.switch_page("views/analyze.py").run()
    app.text_input[0].set_value("AAPL").run()
    ok(app)
    for iv in ("Εβδομάδα", "1 ώρα", "5 λεπτά", "Ημέρα"):
        app.segmented_control(key="iv").set_value(iv).run()
        ok(app)
    for kind in ("Heikin-Ashi", "Γραμμή", "Ράβδοι OHLC"):
        app.selectbox(key="kind").set_value(kind).run()
        ok(app)
    app.multiselect(key="pnl").set_value(["Όγκος", "RSI", "MACD", "Stochastic"]).run()
    app.multiselect(key="ovl").set_value(["Bollinger", "Ichimoku", "EMA 20"]).run()
    ok(app)
    assert app.text_input[0].value == "AAPL"     # το σύμβολο μένει μετά από αλλαγές


def test_sidebar_search_opens_analysis(app):
    app.switch_page("views/markets.py").run()
    app.sidebar.text_input[0].set_value("MSFT")
    app.sidebar.button[0].click().run()
    ok(app)
    assert app.text_input(key="q_input").value == "MSFT"


def test_watchlist_add_and_price_alert(app):
    import db
    app.switch_page("views/watchlist.py").run()
    ok(app)
    uid = db.check_local_user("test@example.com", "Secret123!")["id"]
    n0 = len(db.list_price_alerts(uid))
    db.add_price_alert(uid, "MSFT", "above", 500.0, "test")
    app.run()
    ok(app)
    assert len(db.list_price_alerts(uid)) == n0 + 1
    assert any("MSFT" in str(df.value.to_string()) for df in app.dataframe)


def test_tools_tabs(app):
    app.switch_page("views/tools.py").run()
    ok(app)
    app.text_input(key="fib_t").set_value("AAPL").run()
    app.text_input(key="piv_t").set_value("AAPL").run()
    ok(app)
    app.multiselect(key="cmp").set_value(["AAPL", "BTC-EUR", "^GSPC"]).run()
    ok(app)
