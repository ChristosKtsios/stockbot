import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analysis as A
import market as M
import plotting as PL
import technicals as TA


def test_summary_counts_and_labels():
    d = A.demo_prices(2, 400)
    s = TA.summary(d)
    assert s["ma"]["buy"] + s["ma"]["sell"] + s["ma"]["neutral"] == len(s["ma"]["rows"]) == 12
    assert len(s["osc"]["rows"]) >= 8 and -1 <= s["score"] <= 1
    assert TA.label(-0.8) == "Ισχυρή πώληση" and TA.label(0) == "Ουδέτερο" and TA.label(0.7) == "Ισχυρή αγορά"


def test_uptrend_is_buy():
    d = A.demo_prices(1, 300)
    d[["Open", "High", "Low", "Close"]] = np.linspace(50, 150, 300)[:, None] * [1, 1.01, 0.99, 1]
    assert TA.summary(d)["ma"]["label"] == "Ισχυρή αγορά"


def test_pivots_order_and_resample():
    d = A.demo_prices(3, 300)
    p = TA.pivots(d)
    assert (p.loc["Κλασικά"].diff().dropna() > 0).all()
    w = TA.resample(d, "W")
    assert len(w) < len(d) and (w.High >= w.Low).all()


def test_pro_chart_all_options():
    d = A.demo_prices(4, 500)
    fig = PL.pro_chart(d, "X", None, "Heikin-Ashi", PL.OVERLAYS, PL.PANELS, log=True, window=250)
    assert len(fig.data) > 10


def test_quotes_and_movers_demo(monkeypatch):
    monkeypatch.setenv("DEMO", "1")
    data = M.download(["AAA", "BBB", "CCC", "BTC-EUR"])
    q = M.quote_table(data)
    assert len(q) == 4 and set(M.movers(data)) == {"Κερδισμένες", "Χαμένες", "Πιο ενεργές"}
    ks = M.key_stats("AAA", data["AAA"])
    assert ks["Εύρος 52 εβδ."][0] <= ks["Εύρος 52 εβδ."][1]
    assert M.fmt_big(1.5e9) == "1.50 δισ."
