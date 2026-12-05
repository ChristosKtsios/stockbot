"""
Βάση δεδομένων: λογαριασμοί χρηστών και αποθηκευμένες αναλύσεις.
Τοπικά:  SQLite (αρχείο stockbot.db).
Online:  ορίζεις DATABASE_URL (π.χ. δωρεάν Postgres στο Supabase / Neon).
"""
import hashlib
import hmac
import json
import os
import secrets
import zlib
from datetime import datetime, timezone

from sqlalchemy import (Column, DateTime, Float, ForeignKey, Integer, LargeBinary, MetaData,
                        String, Table, Text, UniqueConstraint, create_engine, delete, insert,
                        select, update)

meta = MetaData()

users = Table(
    "users", meta,
    Column("id", Integer, primary_key=True),
    Column("user_key", String(320), unique=True, nullable=False),  # "local:email" ή "google:email"
    Column("email", String(320), nullable=False),
    Column("display_name", String(120)),
    Column("pw_hash", String(128)),   # μόνο για τοπικούς λογαριασμούς
    Column("salt", String(64)),
    Column("created_at", DateTime(timezone=True)),
)

analyses = Table(
    "analyses", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("ticker", String(32), nullable=False),
    Column("name", String(200)),
    Column("exchange", String(120)),
    Column("period", String(8)),
    Column("data_date", String(10)),     # ημερομηνία τελευταίου κεριού
    Column("price", Float),
    Column("score", Integer),
    Column("decision", String(40)),
    Column("verdicts", Text),            # JSON
    Column("backtest", Text),            # JSON
    Column("figure", LargeBinary),       # Plotly JSON, συμπιεσμένο
    Column("note", Text),
    Column("created_at", DateTime(timezone=True)),
)

watch = Table(
    "watchlist", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True),
    Column("ticker", String(32)),
    UniqueConstraint("user_id", "ticker"),
)

holdings = Table(
    "holdings", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("ticker", String(32), nullable=False),
    Column("quantity", Float, nullable=False),
    Column("avg_price", Float, nullable=False),
    Column("buy_date", String(10)),
    Column("broker", String(80)),
    Column("note", Text),
    Column("created_at", DateTime(timezone=True)),
)

forecast_log = Table(
    "forecast_log", meta,
    Column("id", Integer, primary_key=True),
    Column("ticker", String(32), nullable=False),
    Column("data_date", String(10), nullable=False),
    Column("price", Float), Column("lo68", Float), Column("hi68", Float),
    Column("lo95", Float), Column("hi95", Float), Column("drop_risk", Float), Column("exposure", Float),
    Column("vol", Float), Column("model", String(20)),
    Column("created_at", DateTime(timezone=True)),
    UniqueConstraint("ticker", "data_date"),
)

settings = Table(
    "user_settings", meta,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("key", String(64), primary_key=True),
    Column("value", Text),
)

alerts_sent = Table(
    "alerts_sent", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, index=True),
    Column("ticker", String(32)),
    Column("data_date", String(10)),
    UniqueConstraint("user_id", "ticker", "data_date"),
)

price_alerts = Table(
    "price_alerts", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("ticker", String(32), nullable=False),
    Column("kind", String(12), nullable=False),     # above | below | move
    Column("value", Float, nullable=False),         # τιμή ή % (για move)
    Column("note", Text),
    Column("active", Integer, default=1),
    Column("created_at", DateTime(timezone=True)),
    Column("triggered_at", DateTime(timezone=True)),
    Column("triggered_price", Float),
)

comments = Table(
    "comments", meta,
    Column("id", Integer, primary_key=True),
    Column("ticker", String(32), index=True, nullable=False),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("author", String(80)),
    Column("body", Text, nullable=False),
    Column("created_at", DateTime(timezone=True)),
    Column("reports", Integer, default=0),
    Column("hidden", Integer, default=0),
)
comment_reports = Table(
    "comment_reports", meta,
    Column("comment_id", Integer, primary_key=True),
    Column("user_id", Integer, primary_key=True),
    Column("reason", String(200)),
    Column("created_at", DateTime(timezone=True)),
)
votes = Table(
    "votes", meta,
    Column("ticker", String(32), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("vote", Integer, nullable=False),          # +1 ανοδικό, −1 πτωτικό
    Column("updated_at", DateTime(timezone=True)),
)

chart_drawings = Table(
    "chart_drawings", meta,
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("ticker", String(32), primary_key=True),
    Column("data", Text, nullable=False),          # JSON {"shapes": [...], "notes": [...]}
    Column("updated_at", DateTime(timezone=True)),
)

folders = Table(
    "folders", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("name", String(80), nullable=False),
    Column("parent_id", Integer, ForeignKey("folders.id", ondelete="SET NULL"), nullable=True),
    Column("created_at", DateTime(timezone=True)),
)

# Ξεχωριστός πίνακας (όχι νέες στήλες στο analyses) ώστε οι υπάρχουσες βάσεις να αναβαθμίζονται αυτόματα.
analysis_meta = Table(
    "analysis_meta", meta,
    Column("analysis_id", Integer, ForeignKey("analyses.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("folder_id", Integer, ForeignKey("folders.id", ondelete="SET NULL"), nullable=True),
    Column("deleted_at", DateTime(timezone=True), nullable=True),     # στον κάδο (αναιρείται)
)

drawing_history = Table(
    "drawing_history", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("ticker", String(32), nullable=False),
    Column("data", Text, nullable=False),
    Column("saved_at", DateTime(timezone=True)),
)

athex_names = Table(                       # ελληνικά ονόματα εταιρειών ΧΑ (από τις επίσημες ανακοινώσεις)
    "athex_names", meta,
    Column("symbol", String(32), primary_key=True),
    Column("name", String(300), nullable=False),
    Column("updated_at", DateTime(timezone=True)),
)

auth_tokens = Table(
    "auth_tokens", meta,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    Column("purpose", String(16), nullable=False),        # "reset" | "verify"
    Column("token_hash", String(64), unique=True, nullable=False),   # μόνο το SHA-256, ποτέ το ίδιο το token
    Column("created_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
    Column("used_at", DateTime(timezone=True)),
)

_engine = None


def engine():
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL") or "sqlite:///stockbot.db"
        if url.startswith("postgres://"):            # Heroku/Supabase παλιό σχήμα
            url = url.replace("postgres://", "postgresql://", 1)
        _engine = create_engine(url, pool_pre_ping=True)
        meta.create_all(_engine)
    return _engine


def now():
    return datetime.now(timezone.utc)


# --------------------------- κωδικοί ---------------------------
PBKDF2_ROUNDS = 310_000   # σύσταση OWASP για PBKDF2-SHA256


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()
    return h, salt


# --------------------------- χρήστες ---------------------------
def create_local_user(email: str, password: str, display_name: str = "") -> int:
    email = email.strip().lower()
    h, salt = hash_password(password)
    with engine().begin() as c:
        r = c.execute(insert(users).values(user_key=f"local:{email}", email=email,
                                           display_name=display_name or email.split("@")[0],
                                           pw_hash=h, salt=salt, created_at=now()))
        return r.inserted_primary_key[0]


def check_local_user(email: str, password: str):
    email = email.strip().lower()
    with engine().connect() as c:
        u = c.execute(select(users).where(users.c.user_key == f"local:{email}")).mappings().first()
    if not u:
        hash_password(password)  # ίδιος χρόνος απόκρισης – δεν αποκαλύπτει αν υπάρχει το email
        return None
    h, _ = hash_password(password, u["salt"])
    return dict(u) if hmac.compare_digest(h, u["pw_hash"]) else None


def local_user_exists(email: str) -> bool:
    with engine().connect() as c:
        return c.execute(select(users.c.id).where(
            users.c.user_key == f"local:{email.strip().lower()}")).first() is not None


def get_or_create_oauth_user(provider: str, email: str, name: str = "") -> dict:
    key = f"{provider}:{email.lower()}"
    with engine().begin() as c:
        u = c.execute(select(users).where(users.c.user_key == key)).mappings().first()
        if u:
            return dict(u)
        c.execute(insert(users).values(user_key=key, email=email.lower(), display_name=name or email,
                                       created_at=now()))
        return dict(c.execute(select(users).where(users.c.user_key == key)).mappings().first())


def change_password(user_id: int, new_password: str) -> None:
    h, salt = hash_password(new_password)
    with engine().begin() as c:
        c.execute(update(users).where(users.c.id == user_id).values(pw_hash=h, salt=salt))


def delete_user(user_id: int) -> None:
    with engine().begin() as c:
        c.execute(delete(analysis_meta).where(analysis_meta.c.user_id == user_id))
        c.execute(delete(analyses).where(analyses.c.user_id == user_id))
        c.execute(delete(holdings).where(holdings.c.user_id == user_id))
        c.execute(delete(settings).where(settings.c.user_id == user_id))
        c.execute(delete(watch).where(watch.c.user_id == user_id))
        c.execute(delete(price_alerts).where(price_alerts.c.user_id == user_id))
        c.execute(delete(alerts_sent).where(alerts_sent.c.user_id == user_id))
        c.execute(delete(comments).where(comments.c.user_id == user_id))
        c.execute(delete(comment_reports).where(comment_reports.c.user_id == user_id))
        c.execute(delete(votes).where(votes.c.user_id == user_id))
        c.execute(delete(chart_drawings).where(chart_drawings.c.user_id == user_id))
        c.execute(delete(auth_tokens).where(auth_tokens.c.user_id == user_id))
        c.execute(delete(drawing_history).where(drawing_history.c.user_id == user_id))
        c.execute(delete(analysis_meta).where(analysis_meta.c.user_id == user_id))
        c.execute(delete(folders).where(folders.c.user_id == user_id))
        c.execute(delete(users).where(users.c.id == user_id))


# --------------------------- αναλύσεις ---------------------------
def save_analysis(user_id: int, *, ticker, name, exchange, period, data_date, price, score,
                  decision, verdicts, backtest, figure_json: str, note: str = "", folder_id: int | None = None) -> int:
    if folder_id is not None and not _own_folder(user_id, folder_id):
        folder_id = None
    with engine().begin() as c:
        r = c.execute(insert(analyses).values(
            user_id=user_id, ticker=ticker, name=name, exchange=exchange, period=period,
            data_date=data_date, price=price, score=score, decision=decision,
            verdicts=json.dumps(verdicts, ensure_ascii=False),
            backtest=json.dumps(backtest, ensure_ascii=False),
            figure=zlib.compress(figure_json.encode(), 6), note=note, created_at=now()))
        aid = r.inserted_primary_key[0]
        c.execute(insert(analysis_meta).values(analysis_id=aid, user_id=user_id, folder_id=folder_id))
        return aid


def list_analyses(user_id: int, trash: bool = False) -> list[dict]:
    """Χωρίς το διάγραμμα (γρήγορη λίστα). trash=True → μόνο όσες είναι στον κάδο."""
    cols = [c for c in analyses.c if c.name != "figure"] + [analysis_meta.c.folder_id, analysis_meta.c.deleted_at]
    j = analyses.outerjoin(analysis_meta, analysis_meta.c.analysis_id == analyses.c.id)
    cond = analysis_meta.c.deleted_at.is_not(None) if trash else analysis_meta.c.deleted_at.is_(None)
    with engine().connect() as c:
        rows = c.execute(select(*cols).select_from(j).where((analyses.c.user_id == user_id) & cond)
                         .order_by(analyses.c.created_at.desc())).mappings().all()
    out = []
    for r in rows:
        d = dict(r)
        d["verdicts"] = json.loads(d["verdicts"] or "[]")
        d["backtest"] = json.loads(d["backtest"] or "{}")
        out.append(d)
    return out


def get_figure(user_id: int, analysis_id: int) -> str | None:
    # ο έλεγχος user_id εξασφαλίζει ότι κανείς δεν βλέπει αναλύσεις άλλου χρήστη
    with engine().connect() as c:
        b = c.execute(select(analyses.c.figure).where(
            (analyses.c.id == analysis_id) & (analyses.c.user_id == user_id))).scalar()
    return zlib.decompress(b).decode() if b else None


def update_note(user_id: int, analysis_id: int, note: str) -> None:
    with engine().begin() as c:
        c.execute(update(analyses).where((analyses.c.id == analysis_id) &
                                         (analyses.c.user_id == user_id)).values(note=note))


def _set_meta(user_id: int, analysis_id: int, **vals) -> bool:
    with engine().begin() as c:
        if not c.execute(select(analyses.c.id).where((analyses.c.id == analysis_id) &
                                                     (analyses.c.user_id == user_id))).scalar():
            return False
        if c.execute(select(analysis_meta.c.analysis_id).where(analysis_meta.c.analysis_id == analysis_id)).scalar():
            c.execute(update(analysis_meta).where(analysis_meta.c.analysis_id == analysis_id).values(**vals))
        else:
            c.execute(insert(analysis_meta).values(analysis_id=analysis_id, user_id=user_id, **vals))
        return True


def trash_analysis(user_id: int, analysis_id: int) -> bool:
    """Στον κάδο: δεν χάνεται, επαναφέρεται όποτε θέλεις."""
    return _set_meta(user_id, analysis_id, deleted_at=now())


def restore_analysis(user_id: int, analysis_id: int) -> bool:
    return _set_meta(user_id, analysis_id, deleted_at=None)


def move_analysis(user_id: int, analysis_id: int, folder_id: int | None) -> bool:
    if folder_id is not None and not _own_folder(user_id, folder_id):
        return False
    return _set_meta(user_id, analysis_id, folder_id=folder_id)


def delete_analysis(user_id: int, analysis_id: int) -> None:
    """Οριστική διαγραφή (μόνο από τον κάδο, με επιβεβαίωση)."""
    with engine().begin() as c:
        if c.execute(select(analyses.c.id).where((analyses.c.id == analysis_id) &
                                                 (analyses.c.user_id == user_id))).scalar():
            c.execute(delete(analysis_meta).where(analysis_meta.c.analysis_id == analysis_id))
            c.execute(delete(analyses).where(analyses.c.id == analysis_id))


# --------------------------- φάκελοι ---------------------------
MAX_FOLDER_DEPTH = 6


def _own_folder(user_id: int, folder_id: int) -> bool:
    with engine().connect() as c:
        return bool(c.execute(select(folders.c.id).where((folders.c.id == folder_id) &
                                                         (folders.c.user_id == user_id))).scalar())


def list_folders(user_id: int) -> list[dict]:
    """Όλοι οι φάκελοι με πλήρη διαδρομή («Τεχνολογία / ΗΠΑ»), ταξινομημένοι αλφαβητικά κατά διαδρομή."""
    with engine().connect() as c:
        rows = [dict(r) for r in c.execute(select(folders).where(folders.c.user_id == user_id)).mappings()]
    by = {r["id"]: r for r in rows}

    def path(r, seen=()):
        p = by.get(r["parent_id"])
        if p is None or p["id"] in seen or len(seen) > MAX_FOLDER_DEPTH:
            return [r["name"]]
        return path(p, seen + (r["id"],)) + [r["name"]]

    for r in rows:
        parts = path(r)
        r["path"] = " / ".join(parts)
        r["depth"] = len(parts) - 1
    return sorted(rows, key=lambda r: r["path"].lower())


def _descendants(rows: list[dict], fid: int) -> set[int]:
    out, todo = set(), [fid]
    while todo:
        x = todo.pop()
        for r in rows:
            if r["parent_id"] == x and r["id"] not in out:
                out.add(r["id"])
                todo.append(r["id"])
    return out


def create_folder(user_id: int, name: str, parent_id: int | None = None) -> int:
    name = (name or "").strip()
    if not 1 <= len(name) <= 80:
        raise ValueError("Το όνομα φακέλου θέλει 1–80 χαρακτήρες.")
    rows = list_folders(user_id)
    if parent_id is not None:
        par = next((r for r in rows if r["id"] == parent_id), None)
        if par is None:
            raise ValueError("Ο φάκελος-γονέας δεν βρέθηκε.")
        if par["depth"] + 1 >= MAX_FOLDER_DEPTH:
            raise ValueError(f"Έως {MAX_FOLDER_DEPTH} επίπεδα υποφακέλων.")
    if any(r["parent_id"] == parent_id and r["name"].lower() == name.lower() for r in rows):
        raise ValueError("Υπάρχει ήδη φάκελος με αυτό το όνομα εκεί.")
    with engine().begin() as c:
        return c.execute(insert(folders).values(user_id=user_id, name=name, parent_id=parent_id,
                                                created_at=now())).inserted_primary_key[0]


def rename_folder(user_id: int, folder_id: int, name: str, parent_id: int | None = ...) -> None:
    """Μετονομασία και (προαιρετικά) μετακίνηση κάτω από άλλο φάκελο."""
    name = (name or "").strip()
    if not 1 <= len(name) <= 80:
        raise ValueError("Το όνομα φακέλου θέλει 1–80 χαρακτήρες.")
    rows = list_folders(user_id)
    me = next((r for r in rows if r["id"] == folder_id), None)
    if me is None:
        raise ValueError("Ο φάκελος δεν βρέθηκε.")
    new_parent = me["parent_id"] if parent_id is ... else parent_id
    if new_parent is not None:
        if new_parent == folder_id or new_parent in _descendants(rows, folder_id):
            raise ValueError("Δεν γίνεται να μπει φάκελος μέσα στον εαυτό του.")
        if not any(r["id"] == new_parent for r in rows):
            raise ValueError("Ο φάκελος-γονέας δεν βρέθηκε.")
    if any(r["id"] != folder_id and r["parent_id"] == new_parent and r["name"].lower() == name.lower() for r in rows):
        raise ValueError("Υπάρχει ήδη φάκελος με αυτό το όνομα εκεί.")
    with engine().begin() as c:
        c.execute(update(folders).where((folders.c.id == folder_id) & (folders.c.user_id == user_id))
                  .values(name=name, parent_id=new_parent))


def delete_folder(user_id: int, folder_id: int) -> None:
    """Διαγράφει ΜΟΝΟ τον φάκελο. Ό,τι είχε μέσα (αναλύσεις και υποφάκελοι) ανεβαίνει στον γονέα του.
    Καμία ανάλυση δεν χάνεται."""
    rows = list_folders(user_id)
    me = next((r for r in rows if r["id"] == folder_id), None)
    if me is None:
        return
    with engine().begin() as c:
        c.execute(update(analysis_meta).where((analysis_meta.c.user_id == user_id) &
                                              (analysis_meta.c.folder_id == folder_id)).values(folder_id=me["parent_id"]))
        c.execute(update(folders).where((folders.c.user_id == user_id) & (folders.c.parent_id == folder_id))
                  .values(parent_id=me["parent_id"]))
        c.execute(delete(folders).where(folders.c.id == folder_id))


# --------------------------- λίστα παρακολούθησης ---------------------------
def get_watchlist(user_id: int) -> list[str]:
    with engine().connect() as c:
        return [r[0] for r in c.execute(select(watch.c.ticker).where(watch.c.user_id == user_id)
                                        .order_by(watch.c.ticker))]


def add_watch(user_id: int, ticker: str) -> None:
    if ticker.upper() in get_watchlist(user_id):
        return
    with engine().begin() as c:
        c.execute(insert(watch).values(user_id=user_id, ticker=ticker.upper()))


def remove_watch(user_id: int, ticker: str) -> None:
    with engine().begin() as c:
        c.execute(delete(watch).where((watch.c.user_id == user_id) & (watch.c.ticker == ticker)))


# --------------------------- θέσεις (μετοχές που έχεις αγοράσει) ---------------------------
def add_holding(user_id: int, ticker: str, quantity: float, avg_price: float, buy_date: str = "",
                broker: str = "", note: str = "") -> int:
    with engine().begin() as c:
        r = c.execute(insert(holdings).values(user_id=user_id, ticker=ticker.upper().strip(), quantity=float(quantity),
                                              avg_price=float(avg_price), buy_date=buy_date or None,
                                              broker=broker or None, note=note or None, created_at=now()))
        return r.inserted_primary_key[0]


def list_holdings(user_id: int) -> list[dict]:
    with engine().connect() as c:
        return [dict(r) for r in c.execute(select(holdings).where(holdings.c.user_id == user_id)
                                           .order_by(holdings.c.ticker)).mappings()]


def update_holding(user_id: int, hid: int, **vals) -> None:
    with engine().begin() as c:
        c.execute(update(holdings).where((holdings.c.id == hid) & (holdings.c.user_id == user_id)).values(**vals))


def delete_holding(user_id: int, hid: int) -> None:
    with engine().begin() as c:
        c.execute(delete(holdings).where((holdings.c.id == hid) & (holdings.c.user_id == user_id)))


# --------------------------- ημερολόγιο προγνώσεων ---------------------------
def log_forecast(ticker: str, fc: dict) -> None:
    """Κρατά μία πρόγνωση ανά μετοχή και ημέρα, για να ελέγχεται αργότερα η ακρίβεια."""
    vals = dict(ticker=ticker.upper(), data_date=fc["date"], price=fc["price"],
                lo68=fc["range68"][0], hi68=fc["range68"][1], lo95=fc["range95"][0], hi95=fc["range95"][1],
                drop_risk=fc["drop_risk"], exposure=fc["exposure"], vol=fc["vol"],
                model=fc.get("vol_model", ""), created_at=now())
    try:
        with engine().begin() as c:
            exists = c.execute(select(forecast_log.c.id).where((forecast_log.c.ticker == vals["ticker"]) &
                                                              (forecast_log.c.data_date == vals["data_date"]))).first()
            if not exists:
                c.execute(insert(forecast_log).values(**vals))
    except Exception:
        pass


def list_forecasts(tickers: list[str] | None = None) -> list[dict]:
    q = select(forecast_log).order_by(forecast_log.c.data_date.desc())
    if tickers:
        q = q.where(forecast_log.c.ticker.in_([t.upper() for t in tickers]))
    with engine().connect() as c:
        return [dict(r) for r in c.execute(q).mappings()]


# --------------------------- ρυθμίσεις χρήστη / ειδοποιήσεις ---------------------------
def get_setting(user_id: int, key: str, default=None):
    with engine().connect() as c:
        v = c.execute(select(settings.c.value).where((settings.c.user_id == user_id) & (settings.c.key == key))).scalar()
    return default if v is None else v


def set_setting(user_id: int, key: str, value) -> None:
    with engine().begin() as c:
        c.execute(delete(settings).where((settings.c.user_id == user_id) & (settings.c.key == key)))
        if value not in (None, ""):
            c.execute(insert(settings).values(user_id=user_id, key=key, value=str(value)))


def users_with_setting(key: str) -> list[tuple[int, str]]:
    with engine().connect() as c:
        return [(r[0], r[1]) for r in c.execute(select(settings.c.user_id, settings.c.value).where(settings.c.key == key))]


def mark_alert(user_id: int, ticker: str, data_date: str) -> bool:
    """True αν δεν είχε σταλεί ήδη ειδοποίηση για αυτή τη μετοχή/ημέρα."""
    try:
        with engine().begin() as c:
            c.execute(insert(alerts_sent).values(user_id=user_id, ticker=ticker, data_date=data_date))
        return True
    except Exception:
        return False


# --------------------------- ειδοποιήσεις τιμής ---------------------------
ALERT_KINDS = {"above": "Τιμή πάνω από", "below": "Τιμή κάτω από", "move": "Κίνηση ημέρας ≥ (%)",
               # τεχνικοί όροι (ελέγχονται με το ημερήσιο κλείσιμο/τελευταία τιμή)
               "rsi_below": "RSI (14) κάτω από", "rsi_above": "RSI (14) πάνω από",
               "sma200_up": "Τιμή περνά ΠΑΝΩ από τον μέσο όρο 200 ημ.",
               "sma200_down": "Τιμή πέφτει ΚΑΤΩ από τον μέσο όρο 200 ημ.",
               "golden": "Χρυσός σταυρός (SMA 50 πάνω από SMA 200)",
               "death": "Σταυρός θανάτου (SMA 50 κάτω από SMA 200)",
               "high52": "Νέο υψηλό 52 εβδομάδων", "low52": "Νέο χαμηλό 52 εβδομάδων"}
TECH_KINDS = {"rsi_below", "rsi_above", "sma200_up", "sma200_down", "golden", "death", "high52", "low52"}
NO_VALUE_KINDS = TECH_KINDS - {"rsi_below", "rsi_above"}      # δεν χρειάζονται αριθμό


def add_price_alert(user_id: int, ticker: str, kind: str, value: float, note: str = "") -> int:
    if kind not in ALERT_KINDS:
        raise ValueError(kind)
    with engine().begin() as c:
        r = c.execute(insert(price_alerts).values(user_id=user_id, ticker=ticker.strip().upper(), kind=kind,
                                                  value=float(value), note=note, active=1, created_at=now()))
        return int(r.inserted_primary_key[0])


def list_price_alerts(user_id: int | None = None, active_only: bool = False) -> list[dict]:
    q = select(price_alerts)
    if user_id is not None:
        q = q.where(price_alerts.c.user_id == user_id)
    if active_only:
        q = q.where(price_alerts.c.active == 1)
    with engine().connect() as c:
        return [dict(r) for r in c.execute(q.order_by(price_alerts.c.id)).mappings()]


def delete_price_alert(user_id: int, alert_id: int) -> None:
    with engine().begin() as c:
        c.execute(delete(price_alerts).where((price_alerts.c.user_id == user_id) & (price_alerts.c.id == alert_id)))


def trigger_price_alert(alert_id: int, price: float, keep_active: bool = False) -> None:
    with engine().begin() as c:
        c.execute(update(price_alerts).where(price_alerts.c.id == alert_id)
                  .values(active=1 if keep_active else 0, triggered_at=now(), triggered_price=float(price)))


def check_tech_alert(kind: str, value: float, close) -> bool:
    """Τεχνικοί όροι πάνω στη σειρά κλεισιμάτων (pandas Series, τελευταία τιμή = σήμερα).
    Οι «διασταυρώσεις» ισχύουν μόνο την ημέρα που συμβαίνουν (χθες όχι, σήμερα ναι)."""
    import technicals as TA
    c = close.dropna()
    if len(c) < 30:
        return False
    if kind in ("rsi_below", "rsi_above"):
        r = float(TA._rsi(c).iloc[-1])
        return r <= value if kind == "rsi_below" else r >= value
    if kind in ("sma200_up", "sma200_down"):
        if len(c) < 201:
            return False
        m = c.rolling(200).mean()
        was, now_ = c.iloc[-2] > m.iloc[-2], c.iloc[-1] > m.iloc[-1]
        return (not was and now_) if kind == "sma200_up" else (was and not now_)
    if kind in ("golden", "death"):
        if len(c) < 201:
            return False
        f, s_ = c.rolling(50).mean(), c.rolling(200).mean()
        was, now_ = f.iloc[-2] > s_.iloc[-2], f.iloc[-1] > s_.iloc[-1]
        return (not was and now_) if kind == "golden" else (was and not now_)
    if kind in ("high52", "low52"):
        w = c.iloc[-253:-1]
        if len(w) < 200:
            return False
        return c.iloc[-1] > w.max() if kind == "high52" else c.iloc[-1] < w.min()
    return False


def check_alert(kind: str, value: float, price: float, prev_close: float) -> bool:
    """Ισχύει η συνθήκη; above/below: η τιμή πέρασε το όριο · move: |μεταβολή ημέρας| ≥ value %."""
    if kind == "above":
        return price >= value
    if kind == "below":
        return price <= value
    if kind == "move":
        return prev_close > 0 and abs(price / prev_close - 1) * 100 >= value
    return False


# --------------------------- GDPR: φορητότητα & διατήρηση ---------------------------
def export_user_data(user_id: int) -> dict:
    """Όλα τα προσωπικά δεδομένα ενός χρήστη (άρθρο 15 & 20 GDPR), χωρίς τον κρυπτογραφημένο κωδικό."""
    def rows(table, where):
        with engine().connect() as c:
            out = []
            for r in c.execute(select(table).where(where)).mappings():
                d = {}
                for k, v in dict(r).items():
                    if k in ("pw_hash", "salt", "figure"):
                        continue
                    d[k] = v.isoformat() if hasattr(v, "isoformat") else v
                out.append(d)
            return out
    return {
        "exported_at": now().isoformat(),
        "account": rows(users, users.c.id == user_id),
        "settings": rows(settings, settings.c.user_id == user_id),
        "watchlist": rows(watch, watch.c.user_id == user_id),
        "holdings": rows(holdings, holdings.c.user_id == user_id),
        "saved_analyses": rows(analyses, analyses.c.user_id == user_id),
        "price_alerts": rows(price_alerts, price_alerts.c.user_id == user_id),
        "notifications_sent": rows(alerts_sent, alerts_sent.c.user_id == user_id),
        "comments": rows(comments, comments.c.user_id == user_id),
        "votes": rows(votes, votes.c.user_id == user_id),
        "chart_drawings": rows(chart_drawings, chart_drawings.c.user_id == user_id),
        "drawing_history": rows(drawing_history, drawing_history.c.user_id == user_id),
        "folders": rows(folders, folders.c.user_id == user_id),
        "analysis_folders_and_trash": rows(analysis_meta, analysis_meta.c.user_id == user_id),
    }


def purge_alert_log(days: int = 730) -> int:
    """Σβήνει το ημερολόγιο απεσταλμένων ειδοποιήσεων παλαιότερο από `days` ημέρες (ελαχιστοποίηση δεδομένων)."""
    from datetime import timedelta
    cutoff = (now() - timedelta(days=days)).date().isoformat()
    with engine().begin() as c:
        r = c.execute(delete(alerts_sent).where((alerts_sent.c.data_date < cutoff) &
                                                (alerts_sent.c.data_date.op("GLOB")("[0-9]*")
                                                 if engine().dialect.name == "sqlite" else alerts_sent.c.data_date.op("~")("^[0-9]"))))
        return r.rowcount or 0


# --------------------------- κοινότητα ---------------------------
HIDE_AFTER_REPORTS = 3
MAX_COMMENTS_PER_HOUR = 10
_LINK = __import__("re").compile(r"(https?://|www\.|\b[a-z0-9-]+\.(com|gr|io|net|org|xyz|me|ly|app)\b|t\.me/)", 2)


def add_comment(user_id: int, ticker: str, author: str, body: str) -> int:
    """Νέο σχόλιο. Κανόνες: 3–1000 χαρακτήρες, χωρίς συνδέσμους (spam/pump), έως 10 την ώρα."""
    from datetime import timedelta
    body = (body or "").strip()
    if not 3 <= len(body) <= 1000:
        raise ValueError("Το σχόλιο πρέπει να έχει 3–1000 χαρακτήρες.")
    if _LINK.search(body):
        raise ValueError("Δεν επιτρέπονται σύνδεσμοι ή διευθύνσεις ιστοσελίδων/καναλιών.")
    with engine().begin() as c:
        recent = c.execute(select(comments.c.id).where((comments.c.user_id == user_id) &
                                                       (comments.c.created_at >= now() - timedelta(hours=1)))).fetchall()
        if len(recent) >= MAX_COMMENTS_PER_HOUR:
            raise ValueError("Πολλά σχόλια σε λίγο χρόνο – δοκίμασε σε λίγο.")
        r = c.execute(insert(comments).values(ticker=ticker.upper(), user_id=user_id, author=author[:80], body=body,
                                              created_at=now(), reports=0, hidden=0))
        return int(r.inserted_primary_key[0])


def list_comments(ticker: str, include_hidden: bool = False, limit: int = 100) -> list[dict]:
    q = select(comments).where(comments.c.ticker == ticker.upper())
    if not include_hidden:
        q = q.where(comments.c.hidden == 0)
    with engine().connect() as c:
        return [dict(r) for r in c.execute(q.order_by(comments.c.id.desc()).limit(limit)).mappings()]


def report_comment(comment_id: int, user_id: int, reason: str = "") -> bool:
    """Αναφορά (μία ανά χρήστη). Μετά από 3 αναφορές το σχόλιο κρύβεται μέχρι να το δει ο διαχειριστής."""
    with engine().begin() as c:
        if c.execute(select(comment_reports).where((comment_reports.c.comment_id == comment_id) &
                                                   (comment_reports.c.user_id == user_id))).first():
            return False
        c.execute(insert(comment_reports).values(comment_id=comment_id, user_id=user_id, reason=reason[:200],
                                                 created_at=now()))
        n = c.execute(select(comments.c.reports).where(comments.c.id == comment_id)).scalar() or 0
        c.execute(update(comments).where(comments.c.id == comment_id)
                  .values(reports=n + 1, hidden=1 if n + 1 >= HIDE_AFTER_REPORTS else 0))
        return True


def moderate_comment(comment_id: int, action: str) -> None:
    """Διαχειριστής: 'delete' | 'hide' | 'restore'."""
    with engine().begin() as c:
        if action == "delete":
            c.execute(delete(comments).where(comments.c.id == comment_id))
            c.execute(delete(comment_reports).where(comment_reports.c.comment_id == comment_id))
        else:
            c.execute(update(comments).where(comments.c.id == comment_id)
                      .values(hidden=1 if action == "hide" else 0, reports=0 if action == "restore" else comments.c.reports))


def delete_own_comment(user_id: int, comment_id: int) -> None:
    with engine().begin() as c:
        c.execute(delete(comments).where((comments.c.id == comment_id) & (comments.c.user_id == user_id)))


def reported_comments() -> list[dict]:
    with engine().connect() as c:
        return [dict(r) for r in c.execute(select(comments).where(comments.c.reports > 0)
                                           .order_by(comments.c.reports.desc())).mappings()]


def set_vote(user_id: int, ticker: str, vote: int) -> None:
    if vote not in (1, -1, 0):
        raise ValueError(vote)
    t = ticker.upper()
    with engine().begin() as c:
        c.execute(delete(votes).where((votes.c.ticker == t) & (votes.c.user_id == user_id)))
        if vote:
            c.execute(insert(votes).values(ticker=t, user_id=user_id, vote=vote, updated_at=now()))


def sentiment(ticker: str, days: int = 30) -> dict:
    from datetime import timedelta
    with engine().connect() as c:
        rows = c.execute(select(votes.c.vote).where((votes.c.ticker == ticker.upper()) &
                                                    (votes.c.updated_at >= now() - timedelta(days=days)))).fetchall()
    up = sum(1 for r in rows if r[0] > 0)
    dn = sum(1 for r in rows if r[0] < 0)
    return dict(up=up, down=dn, total=up + dn, bull=up / (up + dn) if up + dn else None)


def my_vote(user_id: int, ticker: str) -> int:
    with engine().connect() as c:
        v = c.execute(select(votes.c.vote).where((votes.c.ticker == ticker.upper()) & (votes.c.user_id == user_id))).scalar()
    return int(v or 0)


# --------------------------- σχέδια διαγραμμάτων & ρυθμίσεις οθόνης ---------------------------
MAX_DRAWING_BYTES = 200_000            # ~ χιλιάδες γραμμές ανά σύμβολο· προστασία από κατάχρηση


def get_drawings(user_id: int, ticker: str) -> dict:
    with engine().connect() as c:
        v = c.execute(select(chart_drawings.c.data).where((chart_drawings.c.user_id == user_id) &
                                                          (chart_drawings.c.ticker == ticker.upper()))).scalar()
    try:
        d = json.loads(v) if v else {}
    except ValueError:
        d = {}
    return {"shapes": d.get("shapes", []), "notes": d.get("notes", [])}


def save_drawings(user_id: int, ticker: str, data: dict) -> None:
    clean = {"shapes": [x for x in (data or {}).get("shapes", []) if isinstance(x, dict)][:2000],
             "notes": [x for x in (data or {}).get("notes", []) if isinstance(x, dict)][:500]}
    raw = json.dumps(clean, ensure_ascii=False, default=str)
    if len(raw) > MAX_DRAWING_BYTES:
        raise ValueError("Πάρα πολλά σχέδια σε αυτό το σύμβολο.")
    t = ticker.upper()
    prev = get_drawings(user_id, t)
    if prev != clean and (prev["shapes"] or prev["notes"]):
        _snapshot(user_id, t, prev, removed=(len(clean["shapes"]) + len(clean["notes"]) <
                                             len(prev["shapes"]) + len(prev["notes"])))
    with engine().begin() as c:
        c.execute(delete(chart_drawings).where((chart_drawings.c.user_id == user_id) & (chart_drawings.c.ticker == t)))
        if clean["shapes"] or clean["notes"]:
            c.execute(insert(chart_drawings).values(user_id=user_id, ticker=t, data=raw, updated_at=now()))


HISTORY_KEEP = 300                       # εκδόσεις ανά σύμβολο
HISTORY_EVERY_MIN = 10                   # μία έκδοση ανά 10' όσο σχεδιάζεις· ΠΑΝΤΑ πριν από κάθε σβήσιμο


def _snapshot(user_id: int, ticker: str, data: dict, removed: bool) -> None:
    from datetime import timedelta
    t = now()
    with engine().begin() as c:
        last = c.execute(select(drawing_history.c.saved_at).where(
            (drawing_history.c.user_id == user_id) & (drawing_history.c.ticker == ticker))
            .order_by(drawing_history.c.saved_at.desc()).limit(1)).scalar()
        if not removed and last is not None and _aware(last) > t - timedelta(minutes=HISTORY_EVERY_MIN):
            return
        c.execute(insert(drawing_history).values(user_id=user_id, ticker=ticker, saved_at=t,
                                                 data=json.dumps(data, ensure_ascii=False, default=str)))
        ids = c.execute(select(drawing_history.c.id).where(
            (drawing_history.c.user_id == user_id) & (drawing_history.c.ticker == ticker))
            .order_by(drawing_history.c.saved_at.desc(), drawing_history.c.id.desc())).scalars().all()
        if len(ids) > HISTORY_KEEP:
            c.execute(delete(drawing_history).where(drawing_history.c.id.in_(ids[HISTORY_KEEP:])))


def drawing_versions(user_id: int, ticker: str) -> list[dict]:
    with engine().connect() as c:
        out = []
        for r in c.execute(select(drawing_history).where(
                (drawing_history.c.user_id == user_id) & (drawing_history.c.ticker == ticker.upper()))
                .order_by(drawing_history.c.saved_at.desc(), drawing_history.c.id.desc())).mappings():
            d = json.loads(r["data"])
            out.append(dict(id=r["id"], saved_at=r["saved_at"], shapes=len(d.get("shapes", [])),
                            notes=len(d.get("notes", []))))
        return out


def history_tickers(user_id: int) -> list[str]:
    with engine().connect() as c:
        return sorted(set(c.execute(select(drawing_history.c.ticker).where(
            drawing_history.c.user_id == user_id)).scalars().all()))


def restore_drawing_version(user_id: int, version_id: int) -> str | None:
    """Επαναφέρει μια παλιά έκδοση. Η τρέχουσα κρατιέται κι αυτή στο ιστορικό (αναιρείται)."""
    with engine().connect() as c:
        r = c.execute(select(drawing_history).where((drawing_history.c.id == version_id) &
                                                    (drawing_history.c.user_id == user_id))).mappings().first()
    if not r:
        return None
    cur = get_drawings(user_id, r["ticker"])
    if cur["shapes"] or cur["notes"]:
        _snapshot(user_id, r["ticker"], cur, removed=True)
    save_drawings(user_id, r["ticker"], json.loads(r["data"]))
    return r["ticker"]


def drawings_index(user_id: int) -> list[dict]:
    """Σε ποια σύμβολα έχει σχέδια ο χρήστης (για τη σελίδα «Αποθηκευμένες αναλύσεις»)."""
    with engine().connect() as c:
        out = []
        for r in c.execute(select(chart_drawings).where(chart_drawings.c.user_id == user_id)
                           .order_by(chart_drawings.c.updated_at.desc())).mappings():
            d = json.loads(r["data"])
            out.append(dict(ticker=r["ticker"], shapes=len(d.get("shapes", [])), notes=len(d.get("notes", [])),
                            updated_at=r["updated_at"]))
        return out


def get_ui(user_id: int, page: str) -> dict:
    try:
        return json.loads(get_setting(user_id, f"ui:{page}", "{}") or "{}")
    except ValueError:
        return {}


def set_ui(user_id: int, page: str, values: dict) -> None:
    set_setting(user_id, f"ui:{page}", json.dumps(values, ensure_ascii=False, default=str))


# ============================ email: επαναφορά κωδικού & επιβεβαίωση ============================
TOKEN_MINUTES = {"reset": 30, "verify": 48 * 60}
MAX_TOKENS_PER_HOUR = 3


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def _th(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def local_user_id(email: str) -> int | None:
    with engine().connect() as c:
        return c.execute(select(users.c.id).where(users.c.user_key == f"local:{email.strip().lower()}")).scalar()


def get_user(user_id: int) -> dict | None:
    with engine().connect() as c:
        u = c.execute(select(users).where(users.c.id == user_id)).mappings().first()
    return dict(u) if u else None


def create_token(user_id: int, purpose: str) -> str | None:
    """Νέο token μίας χρήσης. Ακυρώνει τα προηγούμενα ίδιου σκοπού. None αν ζητήθηκαν πολλά την τελευταία ώρα."""
    from datetime import timedelta
    t = now()
    with engine().begin() as c:
        recent = c.execute(select(auth_tokens.c.created_at).where(
            (auth_tokens.c.user_id == user_id) & (auth_tokens.c.purpose == purpose))).scalars().all()
        if sum(1 for r in recent if _aware(r) > t - timedelta(hours=1)) >= MAX_TOKENS_PER_HOUR:
            return None
        c.execute(update(auth_tokens).where((auth_tokens.c.user_id == user_id) & (auth_tokens.c.purpose == purpose) &
                                            auth_tokens.c.used_at.is_(None)).values(used_at=t))
        c.execute(delete(auth_tokens).where(auth_tokens.c.expires_at < t - timedelta(days=7)))   # καθάρισμα
        raw = secrets.token_urlsafe(32)
        c.execute(insert(auth_tokens).values(user_id=user_id, purpose=purpose, token_hash=_th(raw), created_at=t,
                                             expires_at=t + timedelta(minutes=TOKEN_MINUTES[purpose])))
    return raw


def use_token(raw: str, purpose: str, consume: bool = True) -> int | None:
    """Επιστρέφει τον χρήστη αν το token είναι έγκυρο, δεν έχει λήξει και δεν έχει χρησιμοποιηθεί."""
    if not raw or len(raw) > 200:
        return None
    t = now()
    with engine().begin() as c:
        r = c.execute(select(auth_tokens).where((auth_tokens.c.token_hash == _th(raw)) &
                                                (auth_tokens.c.purpose == purpose))).mappings().first()
        if not r or r["used_at"] is not None or _aware(r["expires_at"]) < t:
            return None
        if consume:
            c.execute(update(auth_tokens).where(auth_tokens.c.id == r["id"]).values(used_at=t))
        return r["user_id"]


def mark_verified(user_id: int) -> None:
    set_setting(user_id, "email_verified", now().isoformat())


def is_verified(user_id: int) -> bool:
    return bool(get_setting(user_id, "email_verified"))


# ============================ Χρηματιστήριο Αθηνών: ελληνικά ονόματα ============================
def save_athex_names(names: dict) -> int:
    """Προσθέτει/ενημερώνει {σύμβολο: ελληνικό όνομα}. Η λίστα μεγαλώνει μόνη της από τις ανακοινώσεις."""
    names = {k[:32]: v[:300] for k, v in (names or {}).items() if k and v}
    if not names:
        return 0
    t = now()
    with engine().begin() as c:
        have = dict(c.execute(select(athex_names.c.symbol, athex_names.c.name)).all())
        for k, v in names.items():
            if k not in have:
                c.execute(insert(athex_names).values(symbol=k, name=v, updated_at=t))
            elif have[k] != v:
                c.execute(update(athex_names).where(athex_names.c.symbol == k).values(name=v, updated_at=t))
    return len(names)


def get_athex_names() -> dict:
    with engine().connect() as c:
        return dict(c.execute(select(athex_names.c.symbol, athex_names.c.name)).all())
