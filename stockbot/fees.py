"""
Υπολογισμός κόστους συναλλαγών (προμήθειες, τέλη, φόροι, μετατροπή νομίσματος)
==============================================================================
Οι χρεώσεις συγκεντρώθηκαν από δημοσιευμένους τιμοκαταλόγους και συγκρίσεις
(Νοέμβριος 2026). ΑΛΛΑΖΟΥΝ συχνά και πολλές ελληνικές χρηματιστηριακές
διαπραγματεύονται τις τιμές – επιβεβαίωσε πάντα στον τιμοκατάλογο της εταιρείας.
Για τη δική σου χρηματιστηριακή μπορείς να βάλεις τις ακριβείς χρεώσεις σου
(«Δική μου χρηματιστηριακή») στη σελίδα «Λογαριασμός».
"""
from dataclasses import dataclass, field

UPDATED = "Νοέμβριος 2026"

# --- Υποχρεωτικές χρεώσεις ανά αγορά (ανεξάρτητες από χρηματιστηριακή) ---
ATHEX_FEE_PCT = 0.000325      # τέλη χρηματιστηρίου/εκκαθάρισης (0,0325%)
ATHEX_FEE_PER_TICKET = 0.50   # ανά τίτλο ανά πινακίδιο
ATHEX_FEE_PER_ORDER = 0.06    # ανά εκτελεσμένη εντολή
GR_SALES_TAX = 0.001          # φόρος πώλησης μετοχών ΧΑ 0,10%
US_SEC_FEE = 20.60 / 1_000_000   # επί αξίας πώλησης
US_FINRA_TAF = 0.000195          # ανά μετοχή πώλησης (μέγ. 9,79$)

MARKETS = {"athex": "🇬🇷 Χρηματιστήριο Αθηνών", "us": "🇺🇸 ΗΠΑ (σε δολάρια)",
           "eu": "🇪🇺 Ευρωζώνη (σε ευρώ)", "other": "🌍 Άλλες αγορές (άλλο νόμισμα)",
           "crypto": "🪙 Κρυπτονομίσματα"}


def market_of(ticker: str) -> str:
    """Κατηγορία κόστους: ΧΑ, ΗΠΑ (USD), ευρώ, ή άλλο νόμισμα."""
    import fx
    import crypto
    if crypto.is_crypto(ticker):
        return "crypto"
    if ticker.upper().endswith(".AT"):
        return "athex"
    c = fx.base(fx.currency_of(ticker))[0]
    return "us" if c == "USD" else "eu" if c == "EUR" else "other"


@dataclass
class Rule:
    pct: float = 0.0          # ποσοστό επί της αξίας
    min_fee: float = 0.0      # ελάχιστη χρέωση (€)
    fixed: float = 0.0        # σταθερή χρέωση ανά εντολή (€)
    per_share: float = 0.0    # ανά μετοχή (σε € περίπου)
    max_pct: float = 0.0      # ανώτατη χρέωση ως % (0 = χωρίς)

    def fee(self, amount: float, shares: float = 0.0) -> float:
        f = self.fixed + self.pct * amount + self.per_share * shares
        f = max(f, self.min_fee)
        if self.max_pct:
            f = min(f, self.max_pct * amount)
        return f


@dataclass
class Broker:
    key: str
    name: str
    kind: str                         # "Ελληνική" / "Διεθνής"
    rules: dict                       # αγορά → Rule (ή None = δεν προσφέρεται)
    fx_pct: float = 0.0               # μετατροπή νομίσματος (κάθε φορά)
    custody_pct: float = 0.0          # ετήσια φύλαξη επί της αξίας
    notes: str = ""
    source: str = ""
    monthly_free_limit: float = 0.0   # π.χ. XTB: δωρεάν έως 100.000€/μήνα
    athex_access: str = "?"           # "ναι" / "όχι" / "?" (μη επιβεβαιωμένο)
    extra: dict = field(default_factory=dict)
    free_trades: int = 0              # δωρεάν συναλλαγές τον μήνα (π.χ. Revolut)
    plan_fee_month: float = 0.0       # συνδρομή πακέτου (€/μήνα)


BROKERS = [
    Broker("eurobank", "Eurobank Equities", "Ελληνική",
           {"athex": Rule(pct=0.01, min_fee=5.87), "us": Rule(pct=0.005, min_fee=5.0),
            "eu": Rule(pct=0.005, min_fee=5.0), "other": Rule(pct=0.005, min_fee=5.0)},
           fx_pct=0.0, athex_access="ναι",
           notes="Δημοσιευμένη χρέωση ΧΑ 1% (ελάχ. 5,87€). Εξωτερικό μέσω Eurobank Trader 0,50% (ελάχ. 5€). "
                 "Συχνά διαπραγματεύσιμη για μεγαλύτερα χαρτοφυλάκια. Μετατροπή νομίσματος με τιμή τράπεζας.",
           source="eurobankequities.gr/el/xreoseis"),
    Broker("pantelakis", "Pantelakis Securities", "Ελληνική",
           {"athex": Rule(pct=0.0035, min_fee=5.0), "us": None, "eu": None, "other": None},
           athex_access="ναι",
           notes="Ενδεικτικά: 5€ για συναλλαγή 1.000€ και 17,50€ για 5.000€ στο ΧΑ (≈0,35%, ελάχ. 5€). "
                 "Προσφέρει και ξένες αγορές – οι χρεώσεις τους δεν συμπεριλήφθηκαν.",
           source="etrapeza.gr (Παντελάκης)"),
    Broker("ibkr", "Interactive Brokers (IBKR Pro Fixed)", "Διεθνής",
           {"athex": None, "us": Rule(per_share=0.0046, min_fee=0.92, max_pct=0.01),
            "eu": Rule(pct=0.0005, min_fee=3.0), "other": Rule(pct=0.0008, min_fee=4.0)},
           fx_pct=0.00002,
           notes="ΗΠΑ: 0,005$/μετοχή (ελάχ. 1$, μέγ. 1%). Ευρώπη (ευρώ): 0,05%, ελάχ. 3€ (επιβεβαιωμένο). Άλλες αγορές: εκτίμηση. Πολύ φθηνή μετατροπή νομίσματος. "
                 "Δεν προσφέρει απευθείας το ΧΑ (ελληνικές μετοχές μόνο μέσω γερμανικού τόπου GETTEX, με χρέωση "
                 "φύλαξης 0,38%/έτος).", athex_access="όχι",
           source="interactivebrokers.ie · brokerchooser.com"),
    Broker("trading212", "Trading 212", "Διεθνής",
           {"athex": None, "us": Rule(), "eu": Rule(), "other": Rule()},
           fx_pct=0.0015, athex_access="όχι",
           notes="0 προμήθεια σε μετοχές/ETF. Χρέωση 0,15% μόνο όταν το νόμισμα της μετοχής διαφέρει από του λογαριασμού.",
           source="Trading 212 (σελίδα χρεώσεων) · wise.com"),
    Broker("xtb", "XTB", "Διεθνής",
           {"athex": None, "us": Rule(), "eu": Rule(), "other": Rule()},
           fx_pct=0.005, monthly_free_limit=100_000, athex_access="?",
           extra={"over_limit": Rule(pct=0.002, min_fee=10.0)},
           notes="0% έως 100.000€ συναλλαγές τον μήνα, μετά 0,2% (ελάχ. 10€). Μετατροπή νομίσματος 0,5%. "
                 "Χρέωση αδράνειας 10€/μήνα μετά από 12 μήνες χωρίς συναλλαγή.",
           source="xtb.com (help center)"),
    Broker("traderepublic", "Trade Republic", "Διεθνής",
           {"athex": None, "us": Rule(fixed=1.0), "eu": Rule(fixed=1.0), "other": Rule(fixed=1.0)},
           athex_access="?",
           notes="1€ ανά εντολή. Οι ξένες μετοχές διαπραγματεύονται σε ευρώ σε ευρωπαϊκούς τόπους (μπορεί να υπάρχει "
                 "μεγαλύτερο spread). Εγκαταστάθηκε στην Ελλάδα (λογαριασμός από Οκτ. 2026).",
           source="investing.com · financemagnates.com"),
    Broker("saxo", "Saxo Bank", "Διεθνής",
           {"athex": Rule(pct=0.0008, min_fee=2.0), "us": Rule(pct=0.0008, min_fee=0.92),
            "eu": Rule(pct=0.0008, min_fee=2.0), "other": Rule(pct=0.0008, min_fee=2.0)},
           fx_pct=0.0025, custody_pct=0.0012, athex_access="ναι",
           notes="Από 0,08% (ελάχ. 1$ ΗΠΑ / 2€ Ευρώπη). Φύλαξη 0,12%/έτος. Μετατροπή 0,25–1%. "
                 "Η χρέωση ΧΑ υποτέθηκε ίδια με την ευρωπαϊκή – επιβεβαίωσε.",
           source="freenance.io (σύγκριση Ελλάδας 2026)"),
    Broker("etoro", "eToro", "Διεθνής",
           {"athex": None, "us": Rule(fixed=0.92), "eu": Rule(), "other": Rule()},
           fx_pct=0.0075, athex_access="όχι",
           notes="ΗΠΑ 1–2$ ανά συναλλαγή. Μετατροπή σε δολάρια 0,75%. Ελληνικές μετοχές μόνο ως CFD.",
           source="freenance.io (σύγκριση Ελλάδας 2026)"),
]
BY_KEY = {b.key: b for b in BROKERS}

def _revolut(plan: str, free: int, fee: float, pct: float = 0.0025, crypto_pct: float = 0.0149) -> Broker:
    r = Rule(pct=pct, min_fee=1.0)
    return Broker(f"revolut_{plan.lower()}", f"Revolut {plan}", "Διεθνής",
                  {"athex": None, "us": r, "eu": r, "other": None, "crypto": Rule(pct=crypto_pct, min_fee=0.99)},
                  fx_pct=0.0, athex_access="όχι",
                  free_trades=free, plan_fee_month=fee,
                  notes=f"{free} δωρεάν συναλλαγ{'ή' if free == 1 else 'ές'} τον μήνα, μετά {pct:.2%} (ελάχ. 1€). "
                        f"Κρύπτο στην εφαρμογή: {crypto_pct:.2%} (ελάχ. ~0,99€ για μικρά ποσά). Κλασματικές μετοχές. Κυρίως μετοχές ΗΠΑ και λίγες ευρωπαϊκές. Μετατροπή νομίσματος δωρεάν "
                        "εντός ορίου πακέτου (μετά ~0,5%, και επιπλέον τα Σαββατοκύριακα). Τα όρια άλλαξαν στις 6/10/2026 – επιβεβαίωσε στην εφαρμογή.",
                  source="Revolut (Fee Disclosure Trading) · euinvestinghub.com")


BROKERS += [_revolut("Standard", 1, 0.0), _revolut("Plus", 3, 3.99), _revolut("Premium", 5, 7.99, crypto_pct=0.0099),
            _revolut("Metal", 10, 14.99, crypto_pct=0.0099), _revolut("Ultra", 10, 45.0, pct=0.0012, crypto_pct=0.0099),
            Broker("revolut_x", "Revolut X (μόνο κρύπτο)", "Διεθνής",
                   {"athex": None, "us": None, "eu": None, "other": None, "crypto": Rule(pct=0.0009)},
                   athex_access="όχι",
                   notes="Ανταλλακτήριο κρύπτο της Revolut: 0% για εντολή ορίου που περιμένει (maker), 0,09% για άμεση "
                         "εκτέλεση (taker). Χρέωση ανάληψης σε εξωτερικό πορτοφόλι. Μόνο κρυπτονομίσματα.",
                   source="revolut.com/legal/crypto-exchange-fees")]
BY_KEY = {b.key: b for b in BROKERS}


def annual_cost_trades(broker: Broker, trades_per_year: float, avg_trade_eur: float, market: str = "us") -> dict | None:
    """Ετήσιο κόστος για Ν συναλλαγές, λαμβάνοντας υπόψη δωρεάν συναλλαγές και συνδρομή."""
    one = trade_cost(broker, market, avg_trade_eur, "buy")
    if one is None:
        return None
    free = 0 if market == "crypto" else broker.free_trades      # οι δωρεάν συναλλαγές αφορούν μόνο μετοχές
    paid = max(0.0, trades_per_year - 12 * free)
    trading = paid * one["total"] + (trades_per_year - paid) * (one["total"] - one["commission"])
    subscription = 12 * broker.plan_fee_month
    return dict(trading=trading, subscription=subscription, total=trading + subscription, paid_trades=paid)


def custom_broker(pct: float, min_fee: float, fixed: float, fx_pct: float, custody_pct: float = 0.0,
                  name: str = "Δική μου χρηματιστηριακή") -> Broker:
    r = Rule(pct=pct, min_fee=min_fee, fixed=fixed)
    return Broker("custom", name, "Δική μου", {m: r for m in MARKETS}, fx_pct=fx_pct,
                  custody_pct=custody_pct, athex_access="ναι", notes="Χρεώσεις που όρισες εσύ.")


def trade_cost(broker: Broker, market: str, amount: float, side: str = "buy", price: float = 0.0,
               monthly_turnover: float = 0.0) -> dict | None:
    """Κόστος μίας συναλλαγής. Το amount ΠΡΕΠΕΙ να είναι σε €. None αν δεν προσφέρεται η αγορά."""
    rule = broker.rules.get(market)
    if rule is None:
        return None
    shares = amount / price if price > 0 else amount / 50
    if broker.monthly_free_limit and monthly_turnover + amount > broker.monthly_free_limit:
        over = max(0.0, monthly_turnover + amount - broker.monthly_free_limit)
        commission = broker.extra["over_limit"].fee(min(over, amount), shares)
    else:
        commission = rule.fee(amount, shares)
    fx = broker.fx_pct * amount if market in ("us", "other") else 0.0
    exch = tax = 0.0
    if market == "athex":
        exch = ATHEX_FEE_PCT * amount + ATHEX_FEE_PER_TICKET + ATHEX_FEE_PER_ORDER
        if side == "sell":
            tax = GR_SALES_TAX * amount
    elif market == "us" and side == "sell":
        exch = US_SEC_FEE * amount + min(US_FINRA_TAF * shares, 9.79) * 0.92
    total = commission + fx + exch + tax
    return dict(commission=commission, fx=fx, exchange=exch, tax=tax, total=total,
                pct=total / amount if amount else 0.0)


def round_trip(broker: Broker, market: str, amount: float, price: float = 0.0) -> dict | None:
    b = trade_cost(broker, market, amount, "buy", price)
    s = trade_cost(broker, market, amount, "sell", price)
    if b is None:
        return None
    return dict(buy=b["total"], sell=s["total"], total=b["total"] + s["total"],
                pct=(b["total"] + s["total"]) / amount if amount else 0.0)


def annual_cost(broker: Broker, market: str, amount: float, trades_per_year: int, avg_holding: float,
                price: float = 0.0) -> dict | None:
    """Ετήσιο κόστος για trades_per_year συναλλαγές (αγορές+πωλήσεις) αξίας amount και μέση αξία χαρτοφυλακίου."""
    one = trade_cost(broker, market, amount, "buy", price)
    if one is None:
        return None
    sell = trade_cost(broker, market, amount, "sell", price)
    per_trade = (one["total"] + sell["total"]) / 2
    trading = per_trade * trades_per_year
    custody = broker.custody_pct * avg_holding
    return dict(per_trade=per_trade, trading=trading, custody=custody, total=trading + custody)


def compare(market: str, amount: float, trades_per_year: int = 12, avg_holding: float = 10_000,
            price: float = 0.0, extra: list | None = None) -> list[dict]:
    rows = []
    for b in BROKERS + (extra or []):
        rt = round_trip(b, market, amount, price)
        an = annual_cost(b, market, amount, trades_per_year, avg_holding, price)
        rows.append(dict(key=b.key, name=b.name, kind=b.kind, available=rt is not None,
                         buy=rt["buy"] if rt else None, sell=rt["sell"] if rt else None,
                         round_trip=rt["total"] if rt else None, round_trip_pct=rt["pct"] if rt else None,
                         annual=an["total"] if an else None, notes=b.notes, source=b.source,
                         athex_access=b.athex_access))
    return sorted(rows, key=lambda r: (not r["available"], r["annual"] if r["annual"] is not None else 1e18))
