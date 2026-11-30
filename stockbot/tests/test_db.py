"""Έλεγχοι λογαριασμών και απομόνωσης δεδομένων μεταξύ χρηστών."""
import importlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_accounts_and_isolation(tmp_path):
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_path}/t.db"
    import db
    importlib.reload(db)
    a = db.create_local_user("a@x.com", "password1")
    b = db.create_local_user("b@x.com", "password2")
    assert db.check_local_user("A@X.com ", "password1")["id"] == a
    assert db.check_local_user("a@x.com", "wrong") is None
    aid = db.save_analysis(a, ticker="OPAP.AT", name="OPAP", exchange="GR", period="2y",
                           data_date="2026-11-27", price=1.0, score=3, decision="ΑΓΟΡΑ",
                           verdicts=[], backtest={}, figure_json='{"data": []}', note="n")
    assert len(db.list_analyses(a)) == 1 and db.list_analyses(b) == []
    assert db.get_figure(b, aid) is None and db.get_figure(a, aid) == '{"data": []}'
    db.delete_analysis(b, aid)          # ο b δεν μπορεί να σβήσει ανάλυση του a
    assert len(db.list_analyses(a)) == 1
    db.delete_user(a)
    assert db.check_local_user("a@x.com", "password1") is None
