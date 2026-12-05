"""
Πλήρες αντίγραφο ασφαλείας της βάσης (όλοι οι πίνακες) σε ένα συμπιεσμένο αρχείο JSON, και επαναφορά του.

    python backup.py                       # → backups/stockbot_YYYY-MM-DD_HHMM.json.gz
    python backup.py --out αρχείο.json.gz
    python backup.py --restore αρχείο.json.gz      # σε ΑΔΕΙΑ βάση (π.χ. ο νέος σου server)

Η βάση είναι αυτή του DATABASE_URL (αλλιώς το τοπικό stockbot.db). Το GitHub Actions το τρέχει κάθε βράδυ
(.github/workflows/backup.yml) και κρατά τα αρχεία 90 ημέρες. Επιπλέον: κατέβαζε ένα αντίγραφο κάθε μήνα στον
υπολογιστή σου. Το αρχείο περιέχει προσωπικά δεδομένα (και κρυπτογραφημένους κωδικούς): φύλαξέ το ιδιωτικά.
"""
import argparse
import base64
import gzip
import json
import os
import sys
from datetime import date, datetime, timezone

from sqlalchemy import DateTime, LargeBinary, func, select, text

import db

FORMAT = 1


def _enc(v):
    if isinstance(v, (bytes, bytearray, memoryview)):
        return {"__b64__": base64.b64encode(bytes(v)).decode()}
    if isinstance(v, (datetime, date)):
        return {"__dt__": v.isoformat()}
    return v


def _dec(v, col):
    if isinstance(v, dict) and "__b64__" in v:
        return base64.b64decode(v["__b64__"])
    if isinstance(v, dict) and "__dt__" in v:
        d = datetime.fromisoformat(v["__dt__"])
        if isinstance(col.type, DateTime) and d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d
    return v


def dump() -> dict:
    eng = db.engine()
    out = {"format": FORMAT, "created_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    with eng.connect() as c:
        for t in db.meta.sorted_tables:                    # γονείς πριν από παιδιά
            out["tables"][t.name] = [{k: _enc(v) for k, v in dict(r).items()}
                                     for r in c.execute(select(t)).mappings()]
    return out


def save(path: str) -> dict:
    data = dump()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return {k: len(v) for k, v in data["tables"].items()}


def _insert_folders(c, t, rows):
    """Οι φάκελοι δείχνουν σε φακέλους: πρώτα χωρίς γονέα, μετά συνδέουμε τους γονείς."""
    parents = {r["id"]: r.get("parent_id") for r in rows}
    c.execute(t.insert(), [dict(r, parent_id=None) for r in rows])
    for fid, pid in parents.items():
        if pid is not None:
            c.execute(t.update().where(t.c.id == fid).values(parent_id=pid))


def restore(path: str, force: bool = False) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != FORMAT:
        raise SystemExit("Άγνωστη μορφή αρχείου.")
    eng = db.engine()
    with eng.connect() as c:
        n_users = c.execute(select(func.count()).select_from(db.users)).scalar()
    if n_users and not force:
        raise SystemExit("Η βάση δεν είναι άδεια (έχει χρήστες). Η επαναφορά γίνεται σε άδεια βάση. "
                         "Αν είσαι σίγουρος, πρόσθεσε --force (θα σβήσει ό,τι υπάρχει).")
    counts = {}
    with eng.begin() as c:
        if force:
            for t in reversed(db.meta.sorted_tables):
                c.execute(t.delete())
        for t in db.meta.sorted_tables:
            rows = [{k: _dec(v, t.c[k]) for k, v in r.items() if k in t.c} for r in data["tables"].get(t.name, [])]
            if rows:
                (_insert_folders(c, t, rows) if t.name == "folders" else c.execute(t.insert(), rows))
            counts[t.name] = len(rows)
        if eng.dialect.name == "postgresql":                  # οι αριθμοί id να συνεχίζουν σωστά
            for t in db.meta.sorted_tables:
                pk = list(t.primary_key.columns)
                if len(pk) == 1 and pk[0].autoincrement in (True, "auto") and str(pk[0].type) == "INTEGER":
                    c.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.name}', '{pk[0].name}'), "
                                   f"COALESCE((SELECT MAX({pk[0].name}) FROM {t.name}), 0) + 1, false)"))
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--restore")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.restore:
        counts = restore(a.restore, a.force)
        print("Επαναφορά ολοκληρώθηκε:", counts)
        return
    if os.environ.get("GITHUB_ACTIONS") and not os.environ.get("DATABASE_URL"):
        raise SystemExit("Λείπει το secret DATABASE_URL στο GitHub (Settings → Secrets → Actions).")
    path = a.out or f"backups/stockbot_{datetime.now(timezone.utc):%Y-%m-%d_%H%M}.json.gz"
    counts = save(path)
    print(f"Αντίγραφο: {path} ({os.path.getsize(path) / 1024:.0f} KB)", counts)


if __name__ == "__main__":
    sys.exit(main())
