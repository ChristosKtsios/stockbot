"""
Κατάταξη μετοχών (προτάσεις για περαιτέρω έρευνα)
==================================================
Κύριο κριτήριο: ορμή 12 μηνών χωρίς τον τελευταίο μήνα (Jegadeesh & Titman 1993,
Asness, Moskowitz & Pedersen 2013). Ήταν το μόνο κριτήριο που κέρδισε και στις δύο
περιόδους στη δική μας δοκιμή (κορυφαίο τρίτο: 18,8% vs 14,5% και 27,0% vs 22,6%
ετησίως), αλλά με λίγες μετοχές το αποτέλεσμα δεν είναι στατιστικά σίγουρο.

Πάνω σε αυτό εφαρμόζεται έλεγχος ρίσκου με τα εργαλεία που αποδείχθηκαν αξιόπιστα:
μεταβλητότητα HAR, κίνδυνος πτώσης, προτεινόμενη θέση.
"""
import os

import numpy as np
import pandas as pd

import analysis as A
import forecast as F

MIN_DAYS = 260
MAX_RISK = 0.35          # πάνω από αυτό: «πολύ υψηλός» κίνδυνος → εκτός προτάσεων


def fetch_many(tickers: list[str], period: str = "2y") -> dict[str, pd.DataFrame]:
    """Κατεβάζει πολλές μετοχές μαζί (πιο γρήγορα). DEMO=1 → τεχνητά δεδομένα."""
    tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
    out = {}
    if os.getenv("DEMO") == "1":
        for i, t in enumerate(tickers):
            import crypto
            out[t] = A.demo_prices(seed=abs(hash(t)) % 10_000, n=600, crypto=crypto.is_crypto(t))
        return out
    import yfinance as yf
    raw = yf.download(tickers, period=period, interval="1d", auto_adjust=True, progress=False,
                      group_by="ticker", threads=True)
    for t in tickers:
        try:
            d = raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw
            d = d[["Open", "High", "Low", "Close", "Volume"]].dropna()
            if len(d) >= MIN_DAYS:
                out[t] = A.drop_unfinished_bar(d, t)
        except Exception:
            continue
    return out


def stock_metrics(t: str, d: pd.DataFrame, target_vol: float = F.DEFAULT_TARGET_VOL) -> dict:
    c = d.Close
    fc = F.forecast(d, target_vol)
    return dict(
        ticker=t, price=float(c.iloc[-1]),
        mom_12_1=float(c.iloc[-22] / c.iloc[-253] - 1) if len(c) > 253 else np.nan,
        ret_1m=float(c.iloc[-1] / c.iloc[-22] - 1),
        from_high=float(c.iloc[-1] / d.High.tail(252).max() - 1),
        above_sma200=bool(c.iloc[-1] > c.tail(200).mean()),
        vol=fc["vol"], drop_risk=fc["drop_risk"], exposure=fc["exposure"],
        value_traded=float((c * d.Volume).tail(20).mean()),
        date=fc["date"],
    )


def rank(data: dict[str, pd.DataFrame], target_vol: float = F.DEFAULT_TARGET_VOL,
         min_value_traded: float = 0.0) -> pd.DataFrame:
    rows = []
    for t, d in data.items():
        try:
            rows.append(stock_metrics(t, d, target_vol))
        except Exception:
            continue
    R = pd.DataFrame(rows)
    if R.empty:
        return R
    R = R.dropna(subset=["mom_12_1"])
    R["momentum_pct"] = R.mom_12_1.rank(pct=True)
    R["liquid"] = R.value_traded >= min_value_traded
    R["risk_ok"] = R.drop_risk < MAX_RISK
    tercile = R.momentum_pct >= 2 / 3
    R["category"] = np.select(
        [tercile & R.risk_ok & R.liquid, tercile & ~R.risk_ok, R.momentum_pct <= 1 / 3],
        ["⭐ Πρόταση", "⚠️ Ισχυρή ορμή, υψηλό ρίσκο", "▽ Αδύναμη ορμή"], "· Ουδέτερη")
    return R.sort_values(["category", "momentum_pct"], ascending=[True, False],
                         key=lambda s: s.map({"⭐ Πρόταση": 0, "⚠️ Ισχυρή ορμή, υψηλό ρίσκο": 1,
                                              "· Ουδέτερη": 2, "▽ Αδύναμη ορμή": 3}) if s.name == "category" else s)


# ---------------------------------------------------------------------------
#  Χαρτοφυλάκιο: ρίσκο, συσχετίσεις, συνεισφορά στο ρίσκο
# ---------------------------------------------------------------------------
def portfolio_risk(data: dict[str, pd.DataFrame], values: dict[str, float]) -> dict:
    tick = [t for t in values if t in data and values[t] > 0]
    if not tick:
        return {}
    Cl = pd.DataFrame({t: data[t].Close for t in tick})
    Cl = Cl[Cl.index.dayofweek < 5].ffill()        # κοινές εργάσιμες (τα κρύπτο έχουν και Σαββατοκύριακα)
    R = Cl.pct_change(fill_method=None).dropna(how="all").tail(252)
    R = R.dropna(axis=1, thresh=150).fillna(0)
    tick = list(R.columns)
    w = np.array([values[t] for t in tick], float)
    w = w / w.sum()
    corr = R.corr()
    # μεταβλητότητα ανά μετοχή από την πρόγνωση (HAR), συσχέτιση από το τελευταίο έτος
    vols = np.array([F.forecast(data[t])["vol"] for t in tick])
    cov = np.outer(vols, vols) * corr.values
    pvol = float(np.sqrt(w @ cov @ w))
    contrib = w * (cov @ w) / pvol ** 2 if pvol > 0 else w * 0
    s = pvol * np.sqrt(F.HORIZON / 252)
    q = F.PARAMS["range_q"]
    total = float(sum(values[t] for t in tick))
    return dict(
        tickers=tick, weights=dict(zip(tick, w)), vol=pvol, corr=corr,
        risk_contrib=dict(zip(tick, contrib)),
        diversification=float((w @ vols) / pvol) if pvol > 0 else 1.0,
        avg_corr=float((corr.values.sum() - len(tick)) / max(len(tick) * (len(tick) - 1), 1)),
        range95=(total * np.exp(q[0] * s), total * np.exp(q[3] * s)),
        range68=(total * np.exp(q[1] * s), total * np.exp(q[2] * s)),
        total=total, max_weight=float(w.max()),
    )


# ---------------------------------------------------------------------------
#  Μεγαλύτερες μετοχές κάθε χρηματιστηρίου (δυναμικά, από το Yahoo screener)
# ---------------------------------------------------------------------------
def top_stocks(ex, n: int = 50) -> list[dict]:
    """Οι n μεγαλύτερες μετοχές (κεφαλαιοποίηση) ενός χρηματιστηρίου. Επιστρέφει [{symbol, name, cap}]."""
    if os.getenv("DEMO") == "1":
        return [dict(symbol=f"DM{i:02d}{ex.suffix}", name=f"Demo {ex.country} {i}", cap=1e9 * (n - i))
                for i in range(n)]
    try:
        import yfinance as yf
        from yfinance import EquityQuery as Q
        parts = [Q("eq", ["region", ex.region])]
        if ex.codes:
            parts.append(Q("is-in", ["exchange", *ex.codes]))
        res = yf.screen(Q("and", parts), sortField="intradaymarketcap", sortAsc=False, size=min(n, 250))
        out = []
        for q in res.get("quotes", []):
            sym = q.get("symbol", "")
            if not sym or (ex.suffix and not sym.upper().endswith(ex.suffix)) or (not ex.suffix and "." in sym):
                continue
            out.append(dict(symbol=sym, name=q.get("shortName") or q.get("longName") or sym,
                            cap=q.get("marketCap") or 0))
        return out[:n]
    except Exception:
        return []


def fallback_list(ex) -> list[str]:
    """Αν το screener δεν απαντήσει: έτοιμη λίστα (όπου υπάρχει)."""
    from universes import UNIVERSES
    by_suffix = {".AT": "🇬🇷 Αθήνα – μεγάλες μετοχές", "": "🇺🇸 Dow Jones 30", ".DE": "🇩🇪 DAX 40"}
    if ex.suffix in by_suffix:
        return UNIVERSES[by_suffix[ex.suffix]]["tickers"]
    es = UNIVERSES["🇪🇺 Euro Stoxx 50"]["tickers"]
    return [t for t in es if ex.suffix and t.endswith(ex.suffix)]
