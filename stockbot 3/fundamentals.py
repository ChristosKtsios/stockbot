"""
Θεμελιώδη στοιχεία, αναλυτές, ETF και screener (δωρεάν, από Yahoo Finance μέσω yfinance).
DEMO=1 → τεχνητά δεδομένα για δοκιμές χωρίς internet.
"""
import os

import numpy as np
import pandas as pd

DEMO = lambda: os.getenv("DEMO") == "1"

INCOME = {"Total Revenue": "Έσοδα", "Gross Profit": "Μικτό κέρδος", "Operating Income": "Λειτουργικό κέρδος (EBIT)",
          "EBITDA": "EBITDA", "Net Income": "Καθαρά κέρδη", "Diluted EPS": "Κέρδη ανά μετοχή (EPS)"}
BALANCE = {"Total Assets": "Σύνολο ενεργητικού", "Total Liabilities Net Minority Interest": "Σύνολο υποχρεώσεων",
           "Stockholders Equity": "Ίδια κεφάλαια", "Total Debt": "Συνολικός δανεισμός",
           "Cash And Cash Equivalents": "Μετρητά", "Net Debt": "Καθαρός δανεισμός"}
CASHFLOW = {"Operating Cash Flow": "Λειτουργικές ταμειακές ροές", "Capital Expenditure": "Επενδύσεις (CapEx)",
            "Free Cash Flow": "Ελεύθερες ταμειακές ροές", "Cash Dividends Paid": "Μερίσματα που πληρώθηκαν",
            "Repurchase Of Capital Stock": "Αγορά ιδίων μετοχών"}

ACTIONS = {"up": "⬆️ Αναβάθμιση", "down": "⬇️ Υποβάθμιση", "main": "Διατήρηση", "init": "Έναρξη κάλυψης",
           "reit": "Επανάληψη"}
REGIONS = {"us": "🇺🇸 ΗΠΑ", "gr": "🇬🇷 Ελλάδα", "de": "🇩🇪 Γερμανία", "gb": "🇬🇧 Ηνωμένο Βασίλειο", "fr": "🇫🇷 Γαλλία",
           "it": "🇮🇹 Ιταλία", "es": "🇪🇸 Ισπανία", "nl": "🇳🇱 Ολλανδία", "ch": "🇨🇭 Ελβετία", "se": "🇸🇪 Σουηδία",
           "dk": "🇩🇰 Δανία", "no": "🇳🇴 Νορβηγία", "fi": "🇫🇮 Φινλανδία", "be": "🇧🇪 Βέλγιο", "at": "🇦🇹 Αυστρία",
           "ie": "🇮🇪 Ιρλανδία", "pt": "🇵🇹 Πορτογαλία", "pl": "🇵🇱 Πολωνία", "jp": "🇯🇵 Ιαπωνία", "ca": "🇨🇦 Καναδάς",
           "au": "🇦🇺 Αυστραλία", "hk": "🇭🇰 Χονγκ Κονγκ", "in": "🇮🇳 Ινδία", "kr": "🇰🇷 Κορέα", "tw": "🇹🇼 Ταϊβάν",
           "br": "🇧🇷 Βραζιλία"}
SECTORS = {"Technology": "Τεχνολογία", "Healthcare": "Υγεία", "Financial Services": "Χρηματοοικονομικά",
           "Consumer Cyclical": "Καταναλωτικά (κυκλικά)", "Consumer Defensive": "Καταναλωτικά (αμυντικά)",
           "Industrials": "Βιομηχανία", "Energy": "Ενέργεια", "Communication Services": "Επικοινωνίες",
           "Utilities": "Κοινής ωφέλειας", "Real Estate": "Ακίνητα", "Basic Materials": "Πρώτες ύλες"}


def _pick(df: pd.DataFrame, names: dict) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    rows = [k for k in names if k in df.index]
    out = df.loc[rows].rename(index=names)
    out.columns = [c.strftime("%Y") if hasattr(c, "strftime") and len(out.columns) <= 5 and not isinstance(c, str)
                   else (c.strftime("%m/%Y") if hasattr(c, "strftime") else str(c)) for c in out.columns]
    return out.iloc[:, ::-1]          # παλιότερο → νεότερο


def financials(ticker: str, quarterly: bool = False) -> dict:
    """Αποτελέσματα, ισολογισμός, ταμειακές ροές (4 έτη ή 5 τρίμηνα) + βασικοί δείκτες."""
    if DEMO():
        cols = ["2022", "2023", "2024", "2025"]
        rng = np.random.default_rng(abs(hash(ticker)) % 1000)
        rev = np.cumprod(1 + rng.uniform(0.02, 0.12, 4)) * 50e9
        inc = pd.DataFrame({c: [r, r * .45, r * .25, r * .3, r * .2, 6.1 * r / rev[0]] for c, r in zip(cols, rev)},
                           index=list(INCOME.values()))
        bal = pd.DataFrame({c: [r * 2, r * 1.2, r * .8, r * .4, r * .15, r * .25] for c, r in zip(cols, rev)},
                           index=list(BALANCE.values()))
        cf = pd.DataFrame({c: [r * .28, -r * .06, r * .22, -r * .05, -r * .07] for c, r in zip(cols, rev)},
                          index=list(CASHFLOW.values()))
    else:
        import yfinance as yf
        tk = yf.Ticker(ticker)
        try:
            inc = _pick(tk.quarterly_income_stmt if quarterly else tk.income_stmt, INCOME)
            bal = _pick(tk.quarterly_balance_sheet if quarterly else tk.balance_sheet, BALANCE)
            cf = _pick(tk.quarterly_cashflow if quarterly else tk.cashflow, CASHFLOW)
        except Exception:
            return {}
    ratios = pd.DataFrame()
    if not inc.empty and "Έσοδα" in inc.index:
        r = {}
        rev = inc.loc["Έσοδα"].replace(0, np.nan)
        for k, lab in (("Μικτό κέρδος", "Μικτό περιθώριο"), ("Λειτουργικό κέρδος (EBIT)", "Λειτουργικό περιθώριο"),
                       ("Καθαρά κέρδη", "Καθαρό περιθώριο")):
            if k in inc.index:
                r[lab] = inc.loc[k] / rev
        r["Αύξηση εσόδων"] = rev.pct_change()
        if not bal.empty and "Ίδια κεφάλαια" in bal.index and "Καθαρά κέρδη" in inc.index:
            r["Απόδοση ιδίων κεφαλαίων (ROE)"] = inc.loc["Καθαρά κέρδη"] / bal.loc["Ίδια κεφάλαια"].reindex(inc.columns)
        if not bal.empty and {"Συνολικός δανεισμός", "Ίδια κεφάλαια"} <= set(bal.index):
            r["Δανεισμός / ίδια κεφάλαια"] = bal.loc["Συνολικός δανεισμός"] / bal.loc["Ίδια κεφάλαια"]
        ratios = pd.DataFrame(r).T
    return {"income": inc, "balance": bal, "cashflow": cf, "ratios": ratios}


def analysts(ticker: str) -> dict:
    """Τιμές-στόχοι, κατανομή συστάσεων, πρόσφατες αναβαθμίσεις/υποβαθμίσεις, εκτιμήσεις κερδών."""
    if DEMO():
        return {"targets": {"current": 100.0, "low": 80.0, "mean": 118.0, "median": 120.0, "high": 150.0},
                "recs": pd.DataFrame({"period": ["0m", "-1m", "-2m", "-3m"], "strongBuy": [8, 7, 7, 6], "buy": [20, 21, 19, 18],
                                      "hold": [10, 10, 12, 13], "sell": [2, 2, 2, 3], "strongSell": [0, 0, 1, 1]}),
                "changes": pd.DataFrame({"Ημερομηνία": pd.date_range(end=pd.Timestamp.today(), periods=3).date,
                                         "Εταιρεία": ["Bank A", "Broker B", "Bank C"],
                                         "Από": ["Hold", "Buy", "Buy"], "Σε": ["Buy", "Buy", "Hold"],
                                         "Ενέργεια": [ACTIONS["up"], ACTIONS["main"], ACTIONS["down"]]}),
                "eps": pd.DataFrame({"Μέση εκτίμηση": [1.5, 1.6, 6.2, 7.0], "Αναλυτές": [30, 30, 35, 33]},
                                    index=["Τρέχον τρίμηνο", "Επόμενο τρίμηνο", "Τρέχον έτος", "Επόμενο έτος"])}
    import yfinance as yf
    tk = yf.Ticker(ticker)
    out = {}
    try:
        t = tk.analyst_price_targets
        if t:
            out["targets"] = {k: float(v) for k, v in t.items() if v is not None}
    except Exception:
        pass
    try:
        r = tk.recommendations_summary
        if r is not None and not r.empty:
            out["recs"] = r
    except Exception:
        pass
    try:
        u = tk.upgrades_downgrades
        if u is not None and not u.empty:
            u = u.reset_index().head(12)
            out["changes"] = pd.DataFrame({"Ημερομηνία": pd.to_datetime(u.iloc[:, 0]).dt.date, "Εταιρεία": u.get("Firm"),
                                           "Από": u.get("FromGrade"), "Σε": u.get("ToGrade"),
                                           "Ενέργεια": u.get("Action").map(ACTIONS).fillna(u.get("Action"))
                                           if u.get("Action") is not None else None})
    except Exception:
        pass
    try:
        e = tk.earnings_estimate
        if e is not None and not e.empty:
            lab = {"0q": "Τρέχον τρίμηνο", "+1q": "Επόμενο τρίμηνο", "0y": "Τρέχον έτος", "+1y": "Επόμενο έτος"}
            out["eps"] = pd.DataFrame({"Μέση εκτίμηση": e["avg"], "Χαμηλή": e.get("low"), "Υψηλή": e.get("high"),
                                       "Αναλυτές": e.get("numberOfAnalysts")}).rename(index=lab)
    except Exception:
        pass
    return out


def etf_info(ticker: str) -> dict:
    """Για ETF/αμοιβαία: κόστος, μέγεθος, κορυφαίες συμμετοχές, κλάδοι, κατηγορίες."""
    if DEMO():
        return {"overview": {"Κατηγορία": "Global Large-Cap Blend", "Εταιρεία": "Demo Funds"},
                "expense": 0.0022, "aum": 4.5e10,
                "holdings": pd.DataFrame({"Όνομα": ["Apple", "Microsoft", "NVIDIA", "Amazon", "Alphabet"],
                                          "Βάρος": [0.05, 0.045, 0.04, 0.025, 0.02]}, index=["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"]),
                "sectors": {"Τεχνολογία": 0.25, "Χρηματοοικονομικά": 0.16, "Υγεία": 0.11, "Βιομηχανία": 0.11,
                            "Καταναλωτικά (κυκλικά)": 0.1, "Άλλα": 0.27},
                "assets": {"Μετοχές": 0.99, "Μετρητά": 0.01}}
    import yfinance as yf
    tk = yf.Ticker(ticker)
    out = {}
    try:
        fd = tk.funds_data
    except Exception:
        return {}
    try:
        ov = fd.fund_overview or {}
        out["overview"] = {"Κατηγορία": ov.get("categoryName"), "Εταιρεία": ov.get("family"),
                           "Νομική μορφή": ov.get("legalType")}
    except Exception:
        pass
    try:
        ops = fd.fund_operations
        if ops is not None and not ops.empty:
            col = ops.columns[0]
            for k in ("Annual Report Expense Ratio", "Expense Ratio"):
                if k in ops.index and pd.notna(ops.loc[k, col]):
                    out["expense"] = float(ops.loc[k, col])
                    break
            if "Total Net Assets" in ops.index and pd.notna(ops.loc["Total Net Assets", col]):
                out["aum"] = float(ops.loc["Total Net Assets", col])
    except Exception:
        pass
    try:
        h = fd.top_holdings
        if h is not None and not h.empty:
            out["holdings"] = h.rename(columns={"Name": "Όνομα", "Holding Percent": "Βάρος"})
    except Exception:
        pass
    try:
        sw = fd.sector_weightings or {}
        names = {"technology": "Τεχνολογία", "financial_services": "Χρηματοοικονομικά", "healthcare": "Υγεία",
                 "industrials": "Βιομηχανία", "consumer_cyclical": "Καταναλωτικά (κυκλικά)",
                 "consumer_defensive": "Καταναλωτικά (αμυντικά)", "communication_services": "Επικοινωνίες",
                 "energy": "Ενέργεια", "utilities": "Κοινής ωφέλειας", "realestate": "Ακίνητα",
                 "basic_materials": "Πρώτες ύλες"}
        out["sectors"] = {names.get(k, k): float(v) for k, v in sw.items() if v}
    except Exception:
        pass
    try:
        ac = fd.asset_classes or {}
        names = {"stockPosition": "Μετοχές", "bondPosition": "Ομόλογα", "cashPosition": "Μετρητά",
                 "otherPosition": "Άλλα", "preferredPosition": "Προνομιούχες", "convertiblePosition": "Μετατρέψιμα"}
        out["assets"] = {names.get(k, k): float(v) for k, v in ac.items() if v}
    except Exception:
        pass
    return out


def is_fund(ticker: str, info: dict | None = None) -> bool:
    qt = (info or {}).get("quoteType") if info else None
    if qt:
        return qt in ("ETF", "MUTUALFUND")
    return False


def screen(region: str = "us", sectors: list | None = None, mcap_min: float = 0, pe_max: float | None = None,
           div_min: float = 0, roe_min: float | None = None, sort: str = "intradaymarketcap", size: int = 100) -> pd.DataFrame:
    """Φίλτρο μετοχών (Yahoo screener). Τιμές σε νόμισμα της αγοράς, κεφαλαιοποίηση σε USD."""
    if DEMO():
        rng = np.random.default_rng(1)
        n = 40
        df = pd.DataFrame({"Σύμβολο": [f"DM{i:02d}" for i in range(n)], "Όνομα": [f"Demo {i}" for i in range(n)],
                           "Τιμή": rng.uniform(10, 400, n), "Μεταβολή %": rng.normal(0, 0.015, n),
                           "Κεφαλαιοποίηση": np.sort(rng.uniform(1e9, 3e12, n))[::-1], "P/E": rng.uniform(5, 60, n),
                           "Μερ. απόδοση": rng.uniform(0, 0.06, n), "52 εβδ. %": rng.normal(0.1, 0.3, n)})
        df = df[(df["Κεφαλαιοποίηση"] >= mcap_min) & (df["Μερ. απόδοση"] >= div_min)]
        if pe_max:
            df = df[df["P/E"] <= pe_max]
        return df.head(size).reset_index(drop=True)
    import yfinance as yf
    from yfinance import EquityQuery as Q
    parts = [Q("eq", ["region", region])]
    if sectors:
        parts.append(Q("is-in", ["sector", *sectors]))
    if mcap_min:
        parts.append(Q("gte", ["intradaymarketcap", float(mcap_min)]))
    if pe_max:
        parts.append(Q("btwn", ["peratio.lasttwelvemonths", 0, float(pe_max)]))
    if div_min:
        parts.append(Q("gte", ["forward_dividend_yield", float(div_min) * 100]))
    if roe_min is not None:
        parts.append(Q("gte", ["returnonequity.lasttwelvemonths", float(roe_min) * 100]))
    res = yf.screen(Q("and", parts) if len(parts) > 1 else parts[0], sortField=sort, sortAsc=False, size=min(size, 250))
    rows = []
    for q in res.get("quotes", []):
        dy = q.get("dividendYield")
        if dy is None and q.get("trailingAnnualDividendYield") is not None:
            dy = q["trailingAnnualDividendYield"] * 100
        rows.append({"Σύμβολο": q.get("symbol"), "Όνομα": q.get("shortName") or q.get("longName"),
                     "Τιμή": q.get("regularMarketPrice"), "Μεταβολή %": (q.get("regularMarketChangePercent") or 0) / 100,
                     "Κεφαλαιοποίηση": q.get("marketCap"), "P/E": q.get("trailingPE"),
                     "Μερ. απόδοση": (dy or 0) / 100, "52 εβδ. %": (q.get("fiftyTwoWeekChangePercent") or 0) / 100,
                     "Νόμισμα": q.get("currency")})
    return pd.DataFrame(rows)
