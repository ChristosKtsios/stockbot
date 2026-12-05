"""
Χρηματιστήριο Αθηνών (Euronext Athens): ώρες & αργίες, όλες οι εισηγμένες, ελληνικά ονόματα / αναζήτηση,
ανακοινώσεις εταιρειών, εταιρικές πράξεις (μερίσματα κ.λπ.), δείκτες.

Πηγές:
- Τιμές, λίστα μετοχών, δείκτες: Yahoo Finance (καθυστέρηση 15' για το .AT, όπως και το δωρεάν feed του ΧΑ).
- Ανακοινώσεις & εταιρικές πράξεις: επίσημα RSS του Euronext Athens (athens.euronext.com/el/rss).
- Αργίες & ώρες: επίσημο ημερολόγιο συναλλαγών Euronext Athens (έλεγχος 04/12/2026).
"""
from __future__ import annotations

import html
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

TZ = ZoneInfo("Europe/Athens")
CHECKED = "04/12/2026"
SOURCE = "Euronext Athens"
OPEN, CLOSE = time(10, 15), time(17, 20)          # συνεχής διαπραγμάτευση έως 17:10, δημοπρασία κλεισίματος έως 17:20
DELAY_MIN = 15

# ------------------------------ αργίες (επίσημο ημερολόγιο) ------------------------------
HOLIDAYS = {
    date(2026, 1, 1): "Πρωτοχρονιά", date(2026, 1, 6): "Θεοφάνεια", date(2026, 2, 23): "Καθαρά Δευτέρα",
    date(2026, 3, 25): "25η Μαρτίου", date(2026, 4, 3): "Μεγάλη Παρασκευή (Καθολικών)",
    date(2026, 4, 6): "Δευτέρα του Πάσχα (Καθολικών)", date(2026, 4, 10): "Μεγάλη Παρασκευή",
    date(2026, 4, 13): "Δευτέρα του Πάσχα", date(2026, 5, 1): "Πρωτομαγιά", date(2026, 6, 1): "Αγίου Πνεύματος",
    date(2026, 10, 28): "28η Οκτωβρίου", date(2026, 12, 24): "Παραμονή Χριστουγέννων",
    date(2026, 12, 25): "Χριστούγεννα",
    date(2027, 1, 1): "Πρωτοχρονιά", date(2027, 1, 6): "Θεοφάνεια", date(2027, 3, 15): "Καθαρά Δευτέρα",
    date(2027, 3, 25): "25η Μαρτίου", date(2027, 3, 26): "Μεγάλη Παρασκευή (Καθολικών)",
    date(2027, 3, 29): "Δευτέρα του Πάσχα (Καθολικών)", date(2027, 4, 30): "Μεγάλη Παρασκευή",
    date(2027, 5, 3): "Δευτέρα του Πάσχα", date(2027, 6, 21): "Αγίου Πνεύματος", date(2027, 10, 28): "28η Οκτωβρίου",
    date(2027, 12, 24): "Παραμονή Χριστουγέννων", date(2027, 12, 31): "Παραμονή Πρωτοχρονιάς",
}
HOLIDAYS_KNOWN_UNTIL = date(2027, 12, 31)


def now() -> datetime:
    return datetime.now(TZ)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in HOLIDAYS


def next_trading_day(d: date) -> date:
    d += timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def status(t: datetime | None = None) -> dict:
    """Κατάσταση αγοράς: open | pre | closed | holiday | weekend, με κείμενο για την οθόνη."""
    t = (t or now()).astimezone(TZ)
    d = t.date()
    if d in HOLIDAYS:
        nd = next_trading_day(d)
        return dict(state="holiday", open=False,
                    text=f"Κλειστό – αργία ({HOLIDAYS[d]}). Ανοίγει {nd:%d/%m} στις {OPEN:%H:%M}.")
    if d.weekday() >= 5:
        nd = next_trading_day(d)
        return dict(state="weekend", open=False, text=f"Κλειστό (Σαββατοκύριακο). Ανοίγει {nd:%d/%m} στις {OPEN:%H:%M}.")
    if t.time() < OPEN:
        return dict(state="pre", open=False, text=f"Ανοίγει σήμερα στις {OPEN:%H:%M}.")
    if t.time() <= CLOSE:
        mins = (datetime.combine(d, CLOSE, TZ) - t).seconds // 60
        return dict(state="open", open=True, text=f"Ανοιχτό – κλείνει στις {CLOSE:%H:%M} (σε {mins // 60}ω {mins % 60}λ).")
    nd = next_trading_day(d)
    return dict(state="closed", open=False, text=f"Έκλεισε στις {CLOSE:%H:%M}. Ανοίγει {nd:%d/%m} στις {OPEN:%H:%M}.")


def upcoming_holidays(days: int = 365, today: date | None = None) -> list[tuple[date, str]]:
    today = today or now().date()
    return [(d, n) for d, n in sorted(HOLIDAYS.items()) if today <= d <= today + timedelta(days=days)]


# ------------------------------ ελληνικά ↔ λατινικά ------------------------------
_GR = {"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k", "λ": "l",
       "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f",
       "χ": "ch", "ψ": "ps", "ω": "o"}
# Σύμβολα του ΧΑ γραμμένα με ελληνικά (π.χ. «ΜΟΥΖΚ») → λατινικά όπως στο Yahoo («MOYZK»)
_SYM = {"Α": "A", "Β": "B", "Γ": "G", "Δ": "D", "Ε": "E", "Ζ": "Z", "Η": "H", "Θ": "TH", "Ι": "I", "Κ": "K", "Λ": "L",
        "Μ": "M", "Ν": "N", "Ξ": "X", "Ο": "O", "Π": "P", "Ρ": "P", "Σ": "S", "Τ": "T", "Υ": "Y", "Φ": "F", "Χ": "X",
        "Ψ": "PS", "Ω": "O"}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    """Για αναζήτηση: πεζά, χωρίς τόνους, ελληνικά → greeklish, χωρίς σημεία στίξης («Πειραιώς» = «peiraios»)."""
    s = strip_accents(s).lower()
    s = "".join(_GR.get(c, c) for c in s)
    s = s.replace("ou", "u").replace("ei", "i").replace("oi", "i").replace("ai", "e").replace("ch", "h")
    s = s.replace("y", "i").replace("w", "o").replace("b", "v")
    return re.sub(r"[^a-z0-9]+", "", s)


def to_yahoo(symbol: str) -> str:
    """«ΜΟΥΖΚ» / «MOYZK» / «moyzk.at» → «MOYZK.AT»."""
    s = strip_accents(symbol or "").strip().upper().removesuffix(".AT")
    s = "".join(_SYM.get(c, c) for c in s)
    s = re.sub(r"[^A-Z0-9]", "", s)
    return f"{s}.AT" if s else ""


# Γνωστά ελληνικά ονόματα / ψευδώνυμα για αναζήτηση (τα υπόλοιπα έρχονται αυτόματα από τις ανακοινώσεις)
SEED = {
    "EUROB.AT": "Eurobank", "TPEIR.AT": "Τράπεζα Πειραιώς", "ETE.AT": "Εθνική Τράπεζα National Bank of Greece",
    "ALPHA.AT": "Alpha Bank", "OPTIMA.AT": "Optima bank", "BOCHGR.AT": "Τράπεζα Κύπρου",
    "PPC.AT": "ΔΕΗ DEH Δημόσια Επιχείρηση Ηλεκτρισμού", "MTLN.AT": "Metlen Μυτιληναίος", "HTO.AT": "ΟΤΕ OTE Οργανισμός Τηλεπικοινωνιών", "MOH.AT": "Motor Oil",
    "ELPE.AT": "Helleniq Energy ΕΛΠΕ", "BELA.AT": "Jumbo", "ALWN.AT": "Allwyn ΟΠΑΠ OPAP",
    "AIA.AT": "Διεθνής Αερολιμένας Αθηνών", "TITC.AT": "Titan Τιτάν", "EEE.AT": "Coca-Cola HBC",
    "GEKTERNA.AT": "ΓΕΚ ΤΕΡΝΑ", "CENER.AT": "Cenergy", "AEGN.AT": "Aegean Αεροπορία", "VIO.AT": "Βιοχάλκο Viohalco",
    "ELHA.AT": "ΕΛΒΑΛΧΑΛΚΟΡ Elvalhalcor", "LAMDA.AT": "Lamda Development", "QUEST.AT": "Quest",
    "OTOEL.AT": "Autohellas", "EYDAP.AT": "ΕΥΔΑΠ", "EYAPS.AT": "ΕΥΑΘ",
}


# ------------------------------ όλες οι εισηγμένες ------------------------------
def all_stocks(size: int = 250) -> pd.DataFrame:
    """Όλες οι μετοχές του ΧΑ (Yahoo screener, περιοχή Ελλάδα), με τιμή, μεταβολή, κεφαλαιοποίηση."""
    cols = ["Σύμβολο", "Όνομα", "Τιμή", "Μεταβολή %", "Όγκος", "Κεφαλαιοποίηση", "Κλάδος", "P/E", "Μερ. απόδοση"]
    if os.getenv("DEMO") == "1":
        import numpy as np
        rng = np.random.default_rng(7)
        syms = list(SEED) + [f"DEMO{i}.AT" for i in range(40)]
        sect = ["Τράπεζες", "Ενέργεια", "Βιομηχανία", "Λιανική", "Τηλεπικοινωνίες", "Κατασκευές", "Ακίνητα"]
        n = len(syms)
        return pd.DataFrame({"Σύμβολο": syms, "Όνομα": [SEED.get(s, s.removesuffix(".AT") + " Α.Ε.") for s in syms],
                             "Τιμή": rng.uniform(0.5, 40, n), "Μεταβολή %": rng.normal(0, 0.015, n),
                             "Όγκος": rng.integers(1e3, 5e6, n), "Κεφαλαιοποίηση": np.sort(rng.uniform(2e7, 2e10, n))[::-1],
                             "Κλάδος": [sect[i % len(sect)] for i in range(n)], "P/E": rng.uniform(4, 30, n),
                             "Μερ. απόδοση": rng.uniform(0, 0.08, n)})[cols]
    import yfinance as yf
    from yfinance import EquityQuery as Q
    rows, offset = [], 0
    while True:
        res = yf.screen(Q("eq", ["region", "gr"]), sortField="intradaymarketcap", sortAsc=False,
                        size=min(size, 250), offset=offset)
        quotes = res.get("quotes", []) if isinstance(res, dict) else []
        for q in quotes:
            sym = q.get("symbol") or ""
            if not sym.endswith(".AT"):
                continue
            dy = q.get("dividendYield")
            if dy is None and q.get("trailingAnnualDividendYield") is not None:
                dy = q["trailingAnnualDividendYield"] * 100
            rows.append({"Σύμβολο": sym, "Όνομα": q.get("longName") or q.get("shortName") or sym,
                         "Τιμή": q.get("regularMarketPrice"),
                         "Μεταβολή %": (q.get("regularMarketChangePercent") or 0) / 100,
                         "Όγκος": q.get("regularMarketVolume"), "Κεφαλαιοποίηση": q.get("marketCap"),
                         "Κλάδος": q.get("sector") or q.get("industry") or "", "P/E": q.get("trailingPE"),
                         "Μερ. απόδοση": (dy or 0) / 100})
        total = res.get("total", 0) if isinstance(res, dict) else 0
        offset += len(quotes)
        if not quotes or offset >= min(total or 0, 1000):
            break
    df = pd.DataFrame(rows, columns=cols).drop_duplicates("Σύμβολο")
    return df.reset_index(drop=True)


def search(query: str, stocks: pd.DataFrame | None = None, names: dict | None = None, limit: int = 15) -> list[tuple]:
    """Αναζήτηση με σύμβολο, αγγλικό ή ελληνικό όνομα, με ή χωρίς τόνους, ή σε greeklish.
    Επιστρέφει [(σύμβολο Yahoo, όνομα)]."""
    q = norm(query)
    if not q:
        return []
    cand: dict[str, list[str]] = {}
    for s, n in SEED.items():
        cand.setdefault(s, []).append(n)
    for s, n in (names or {}).items():
        cand.setdefault(s, []).append(n)
    if stocks is not None and len(stocks):
        for s, n in zip(stocks["Σύμβολο"], stocks["Όνομα"]):
            cand.setdefault(s, []).append(str(n))
    scored = []
    for sym, ns in cand.items():
        base = norm(sym.removesuffix(".AT"))
        keys = [norm(x) for x in ns]
        words = {norm(w) for x in ns for w in re.split(r"[\s\-–./,()&]+", x) if w}
        if q == base:
            sc = 0
        elif q in words:                        # ολόκληρη λέξη/ψευδώνυμο, π.χ. «ΔΕΗ», «ΟΤΕ»
            sc = 0.5
        elif base.startswith(q):
            sc = 1
        elif any(k.startswith(q) for k in keys):
            sc = 2
        elif any(q in k for k in keys) or q in base:
            sc = 3
        else:
            continue
        scored.append((sc, len(base), sym, max(ns, key=len)))
    scored.sort()
    return [(s, n) for _, _, s, n in scored[:limit]]


# ------------------------------ ανακοινώσεις / εταιρικές πράξεις ------------------------------
FEEDS = {
    "announcements": "https://athens.euronext.com/el/rss/issuer-announcements",
    "corporate": "https://athens.euronext.com/el/rss/corporate-actions",
    "notices": "https://athens.euronext.com/el/rss/market-notices",
}
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _clean(s: str, n: int = 280) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return (s[: n - 1] + "…") if len(s) > n else s


def parse_feed(xml: bytes) -> list[dict]:
    """RSS του Euronext Athens → [{title, url, when, company, symbol, text, pdf}]."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    out = []
    for it in root.iter("item"):
        f = {}
        for ch in it:
            f[_local(ch.tag)] = (ch.text or "").strip()
        when = pd.to_datetime(f.get("pubDate"), utc=True, errors="coerce")
        if pd.notna(when):
            when = when.tz_convert(TZ)
        sym = to_yahoo(f.get("company-ticker-symbol", "")) if f.get("company-ticker-symbol") else ""
        out.append(dict(title=_clean(f.get("title"), 200), url=f.get("link", ""), when=when,
                        company=f.get("company-name", ""), symbol=sym, text=_clean(f.get("description", "")),
                        pdf=f.get("attachment", "")))
    return out


def _demo_items(kind: str) -> list[dict]:
    t = pd.Timestamp.now(tz=TZ).floor("min")
    comp = [("ΤΡΑΠΕΖΑ ΠΕΙΡΑΙΩΣ Α.Ε.", "TPEIR.AT"), ("ΟΡΓΑΝΙΣΜΟΣ ΤΗΛΕΠΙΚΟΙΝΩΝΙΩΝ ΤΗΣ ΕΛΛΑΔΟΣ Α.Ε.", "HTO.AT"),
            ("ΔΗΜΟΣΙΑ ΕΠΙΧΕΙΡΗΣΗ ΗΛΕΚΤΡΙΣΜΟΥ Α.Ε.", "PPC.AT"), ("JUMBO Α.Ε.Ε.", "BELA.AT")]
    title = {"announcements": "Αγορά ιδίων μετοχών", "corporate": "Αποκοπή μερίσματος 0,40 € ανά μετοχή",
             "notices": "Ανακοίνωση αγοράς"}[kind]
    return [dict(title=f"{title} ({c})", url="https://athens.euronext.com", when=t - pd.Timedelta(hours=3 * i),
                 company=c, symbol=s, text="Δοκιμαστικό κείμενο ανακοίνωσης.", pdf="")
            for i, (c, s) in enumerate(comp * 2)]


def fetch(kind: str = "announcements") -> list[dict]:
    if os.getenv("DEMO") == "1":
        return _demo_items(kind)
    import requests
    try:
        r = requests.get(FEEDS[kind], timeout=10, headers={"User-Agent": "Mozilla/5.0 (stockbot reader)"})
        return parse_feed(r.content) if r.ok else []
    except Exception:
        return []


def names_from(items: list[dict]) -> dict:
    """Ελληνικά ονόματα εταιρειών από τις ανακοινώσεις: {σύμβολο Yahoo: όνομα}."""
    return {i["symbol"]: i["company"] for i in items if i.get("symbol") and i.get("company")}


def for_symbol(items: list[dict], symbol: str, names: list[str] = ()) -> list[dict]:
    """Ανακοινώσεις μιας εταιρείας: ταίριασμα συμβόλου ή ονόματος."""
    sym = to_yahoo(symbol)
    keys = [norm(n)[:12] for n in names if n and len(norm(n)) >= 4]
    out = []
    for i in items:
        if i.get("symbol") == sym or (keys and any(k in norm(i.get("company", "") + i.get("title", "")) for k in keys)):
            out.append(i)
    return out


DIV_RE = re.compile(r"(μέρισμα|μερίσματ|διανομ|επιστροφ[ήη] κεφαλαίου|αποκοπ)", re.I)


def is_distribution(item: dict) -> bool:
    return bool(DIV_RE.search(item.get("title", "") + " " + item.get("text", "")))


# ------------------------------ ειδήσεις ανά εταιρεία ------------------------------
def news_for(items: list[dict], names: list[str]) -> list[dict]:
    """Φιλτράρει γενικές ελληνικές ειδήσεις με το όνομα της εταιρείας (ελληνικά ή λατινικά)."""
    stop = {"ae", "aee", "abee", "sa", "holdings", "group", "omilos", "etaireia", "symmetochon", "simmetohon",
            "anonimi", "tis", "ellados", "bank", "trapeza", "plc", "nv", "inc", "kai"}
    words = set()
    for n in names:
        for w in re.split(r"[\s\-–./,()&]+", strip_accents(n or "")):
            k = norm(w)
            if len(k) >= 4 and k not in stop:
                words.add(k)
    if not words:
        return []
    return [i for i in items if any(w in norm(i.get("title", "")) for w in words)]


# ------------------------------ δείκτες ------------------------------
INDICES = [("GD.AT", "Γενικός Δείκτης"), ("FTSE.AT", "FTSE/ATHEX Large Cap"),
           ("AETF.AT", "Alpha ETF FTSE Athex Large Cap")]
