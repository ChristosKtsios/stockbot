"""
Νομίσματα και μετατροπή σε ευρώ
===============================
Το Yahoo δίνει κάποιες αγορές σε υποδιαίρεση νομίσματος:
Λονδίνο σε πένες (GBp), Τελ Αβίβ σε αγκορότ (ILA), Γιοχάνεσμπουργκ σε σεντς (ZAc),
Κουβέιτ σε φιλς (KWF). Εδώ μετατρέπονται σωστά σε ευρώ.
"""
import os

SUBUNITS = {"GBp": ("GBP", 100), "GBX": ("GBP", 100), "ILA": ("ILS", 100), "ZAc": ("ZAR", 100),
            "ZAC": ("ZAR", 100), "KWF": ("KWD", 1000)}

BY_SUFFIX = {
    ".AT": "EUR", ".L": "GBp", ".DE": "EUR", ".PA": "EUR", ".AS": "EUR", ".BR": "EUR", ".LS": "EUR", ".MI": "EUR",
    ".MC": "EUR", ".SW": "CHF", ".VI": "EUR", ".ST": "SEK", ".OL": "NOK", ".CO": "DKK", ".HE": "EUR", ".WA": "PLN",
    ".IS": "TRY", "": "USD", ".TO": "CAD", ".SA": "BRL", ".MX": "MXN", ".T": "JPY", ".HK": "HKD", ".SS": "CNY",
    ".SZ": "CNY", ".TW": "TWD", ".KS": "KRW", ".NS": "INR", ".BO": "INR", ".SI": "SGD", ".AX": "AUD", ".TA": "ILA",
    ".SR": "SAR", ".JO": "ZAc", ".IR": "EUR", ".IC": "ISK", ".PR": "CZK", ".BD": "HUF", ".RO": "RON", ".TL": "EUR",
    ".RG": "EUR", ".VS": "EUR", ".BA": "ARS", ".SN": "CLP", ".CL": "COP", ".TWO": "TWD", ".KL": "MYR", ".JK": "IDR",
    ".BK": "THB", ".PS": "PHP", ".VN": "VND", ".KA": "PKR", ".NZ": "NZD", ".AE": "AED", ".QA": "QAR", ".KW": "KWF",
    ".CA": "EGP",
}

# Ενδεικτικές ισοτιμίες (1 μονάδα = Χ €) – χρησιμοποιούνται μόνο σε δοκιμαστική λειτουργία ή αν αποτύχει η λήψη
FALLBACK = {"EUR": 1.0, "USD": 0.92, "GBP": 1.17, "CHF": 1.05, "SEK": 0.087, "NOK": 0.085, "DKK": 0.134,
            "PLN": 0.23, "JPY": 0.0061, "CAD": 0.66, "AUD": 0.60, "HKD": 0.118}


def currency_of(ticker: str) -> str:
    t = ticker.upper()
    import crypto
    if crypto.is_crypto(t):
        return crypto.quote_ccy(t)
    if "." in t:
        suf = "." + t.rsplit(".", 1)[1]
        return BY_SUFFIX.get(suf, "USD")
    return "USD"


def base(ccy: str) -> tuple[str, float]:
    """('GBp') → ('GBP', 100): κύριο νόμισμα και διαιρέτης."""
    return SUBUNITS.get(ccy, (ccy, 1))


_cache: dict = {}


def rates_to_eur(currencies) -> dict:
    """1 μονάδα κύριου νομίσματος = Χ €. Λήψη από Yahoo (π.χ. USDEUR=X)."""
    need = sorted({base(c)[0] for c in currencies} - {"EUR"} - set(_cache))
    if need and os.getenv("DEMO") != "1":
        try:
            import yfinance as yf
            syms = [f"{c}EUR=X" for c in need]
            raw = yf.download(syms, period="10d", interval="1d", progress=False, auto_adjust=False)
            close = raw["Close"] if "Close" in raw else raw
            for c, s in zip(need, syms):
                try:
                    v = float((close[s] if s in close else close).dropna().iloc[-1])
                    if v > 0:
                        _cache[c] = v
                except Exception:
                    pass
        except Exception:
            pass
    out = {"EUR": 1.0}
    for c in {base(c)[0] for c in currencies}:
        out[c] = _cache.get(c, FALLBACK.get(c, float("nan")))
    return out


def to_eur(amount: float, ccy: str, rates: dict) -> float:
    main, div = base(ccy)
    return amount / div * rates.get(main, float("nan"))
