"""Χρηματιστήριο Αθηνών: όλες οι εισηγμένες μετοχές και αναζήτηση με ελληνικά ονόματα / greeklish.
Τιμές και λίστα μετοχών: Yahoo Finance (καθυστέρηση 15' για το .AT)."""
from __future__ import annotations

import os
import re
import unicodedata

import pandas as pd

_GR = {"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k", "λ": "l",
       "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f",
       "χ": "ch", "ψ": "ps", "ω": "o"}
# Σύμβολα του ΧΑ γραμμένα με ελληνικά (π.χ. «ΜΟΥΖΚ») → λατινικά όπως στο Yahoo («MOYZK»)
_SYM = {"Α": "A", "Β": "B", "Γ": "G", "Δ": "D", "Ε": "E", "Ζ": "Z", "Η": "H", "Θ": "TH", "Ι": "I", "Κ": "K", "Λ": "L",
        "Μ": "M", "Ν": "N", "Ξ": "X", "Ο": "O", "Π": "P", "Ρ": "P", "Σ": "S", "Τ": "T", "Υ": "Y", "Φ": "F", "Χ": "X",
        "Ψ": "PS", "Ω": "O"}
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
