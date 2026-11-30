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
        c.execute(delete(analyses).where(analyses.c.user_id == user_id))
        c.execute(delete(holdings).where(holdings.c.user_id == user_id))
        c.execute(delete(settings).where(settings.c.user_id == user_id))
        c.execute(delete(watch).where(watch.c.user_id == user_id))
        c.execute(delete(price_alerts).where(price_alerts.c.user_id == user_id))
        c.execute(delete(users).where(users.c.id == user_id))


# --------------------------- αναλύσεις ---------------------------
def save_analysis(user_id: int, *, ticker, name, exchange, period, data_date, price, score,
                  decision, verdicts, backtest, figure_json: str, note: str = "") -> int:
    with engine().begin() as c:
        r = c.execute(insert(analyses).values(
            user_id=user_id, ticker=ticker, name=name, exchange=exchange, period=period,
            data_date=data_date, price=price, score=score, decision=decision,
            verdicts=json.dumps(verdicts, ensure_ascii=False),
            backtest=json.dumps(backtest, ensure_ascii=False),
            figure=zlib.compress(figure_json.encode(), 6), note=note, created_at=now()))
        return r.inserted_primary_key[0]


def list_analyses(user_id: int) -> list[dict]:
    """Χωρίς το διάγραμμα (γρήγορη λίστα)."""
    cols = [c for c in analyses.c if c.name != "figure"]
    with engine().connect() as c:
        rows = c.execute(select(*cols).where(analyses.c.user_id == user_id)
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


def delete_analysis(user_id: int, analysis_id: int) -> None:
    with engine().begin() as c:
        c.execute(delete(analyses).where((analyses.c.id == analysis_id) &
                                         (analyses.c.user_id == user_id)))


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
ALERT_KINDS = {"above": "Τιμή πάνω από", "below": "Τιμή κάτω από", "move": "Κίνηση ημέρας ≥ (%)"}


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


def check_alert(kind: str, value: float, price: float, prev_close: float) -> bool:
    """Ισχύει η συνθήκη; above/below: η τιμή πέρασε το όριο · move: |μεταβολή ημέρας| ≥ value %."""
    if kind == "above":
        return price >= value
    if kind == "below":
        return price <= value
    if kind == "move":
        return prev_close > 0 and abs(price / prev_close - 1) * 100 >= value
    return False
