import importlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_conditions():
    import db
    assert db.check_alert("above", 100, 101, 99) and not db.check_alert("above", 100, 99, 98)
    assert db.check_alert("below", 100, 99, 101) and not db.check_alert("below", 100, 101, 99)
    assert db.check_alert("move", 5, 94, 100) and db.check_alert("move", 5, 106, 100)
    assert not db.check_alert("move", 5, 103, 100)


def test_check_prices_sends_once(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO", "1")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/a.db")
    import db
    importlib.reload(db)
    db._engine = None
    uid = db.create_local_user("p@example.com", "Secret123!", "p")
    db.set_setting(uid, "ntfy_topic", "test-topic")
    a1 = db.add_price_alert(uid, "AAA", "above", 0.01)          # σίγουρα ισχύει
    db.add_price_alert(uid, "AAA", "below", 0.01)               # σίγουρα όχι
    db.add_price_alert(uid, "AAA", "move", 0.0001)              # κίνηση ημέρας
    import alerts
    importlib.reload(alerts)
    sent = []
    monkeypatch.setattr(alerts, "send_all", lambda ch, title, text, priority="default": sent.append(text) or True)
    alerts.check_prices()
    assert len(sent) == 2
    st = {a["id"]: a for a in db.list_price_alerts(uid)}
    assert st[a1]["active"] == 0 and st[a1]["triggered_price"] > 0
    alerts.check_prices()                                        # δεύτερη φορά: τίποτα νέο
    assert len(sent) == 2
    os.environ.pop("DATABASE_URL", None)
