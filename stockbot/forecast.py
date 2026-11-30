"""
Μηχανή πρόγνωσης (έκδοση 2)
===========================
Βασισμένη σε έρευνα σε 29 πραγματικές σειρές (1995–2026), με εκπαίδευση πριν
το 2014 και έλεγχο από το 2014 και μετά (βλ. RESEARCH.md).

Τι προβλέπεται αξιόπιστα και τι όχι:
  ✅ Εύρος τιμής 20 ημερών (μεταβλητότητα EWMA – RiskMetrics, J.P. Morgan 1996)
     έλεγχος: 66,8% εντός του εύρους 68%, 94,3% εντός του εύρους 95%
  ✅ Κίνδυνος πτώσης >10% μέσα σε 20 ημέρες (AUC 0,69 για 2014–2026, 0,62 για 2020–2026·
     καλή βαθμονόμηση έως ~30%, πάνω από 40% τείνει να υπερεκτιμά)
  ✅ Μέγεθος θέσης με στόχευση μεταβλητότητας (Moreira & Muir 2017):
     μέγιστη πτώση −39% αντί −56%, ίδιος περίπου λόγος απόδοσης/ρίσκου
  ❌ Κατεύθυνση (άνοδος/πτώση): καμία θεωρία ή συνδυασμός 39 θεωριών δεν
     ξεπέρασε την τύχη σε άγνωστα δεδομένα (AUC 0,49)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import crypto as CR
import theories as T

# --- παράμετροι εκπαιδευμένες στα δεδομένα 1995–2013 ---
K68, K95 = 0.970, 2.158                                  # συντελεστές εύρους (EWMA, εφεδρικό)
RISK_COEF = dict(log_vol=1.599, log_volratio=-0.336, high52=-0.106, const=0.217)   # εφεδρικό (EWMA)
PARAMS = json.loads(Path(__file__).with_name("model_params.json").read_text())
# v3: HAR-RV (Corsi 2009) με εύρος ημέρας + κενά νύχτας → 25% ακριβέστερη μεταβλητότητα (QLIKE)
EWMA_ALPHA = 0.06                                         # λ = 0,94 (RiskMetrics)
HORIZON = 20
REBALANCE_BAND = 0.10                                     # αλλαγή μόνο αν η θέση διαφέρει ≥10 μονάδες
DEFAULT_TARGET_VOL = 0.20

EVIDENCE = json.loads(Path(__file__).with_name("theory_evidence.json").read_text(encoding="utf-8"))
GRADE_LABEL = {"risk": "🛡️ Προβλέπει ρίσκο", "edge": "🎯 Μικρό πλεονέκτημα",
               "unstable": "⚠️ Ασταθής", "none": "· Χωρίς απόδειξη"}


def ann_days(index) -> int:
    """252 ημέρες συναλλαγών για μετοχές, 365 για αγορές 24/7 (κρύπτο)."""
    return CR.ANN if CR.is_24_7(index) else 252


def ewma_vol(close: pd.Series) -> pd.Series:
    r = close.pct_change()
    return np.sqrt((r ** 2).ewm(alpha=EWMA_ALPHA, adjust=False).mean() * ann_days(close.index))


def har_vol(d: pd.DataFrame) -> pd.Series | None:
    """Πρόβλεψη μεταβλητότητας 20 ημερών με HAR-RV (ετήσια). None αν τα OHLC δεν είναι αξιόπιστα."""
    o, h, l, c = (np.log(d[x]) for x in ("Open", "High", "Low", "Close"))
    ok = d.High > d.Low
    if ok.tail(66).mean() < 0.9:
        return None
    r = c.diff()
    rs = (h - c) * (h - o) + (l - c) * (l - o)
    base = (rs.fillna(0) + (o - c.shift()) ** 2).where(ok, r ** 2)
    comps = [base, base.rolling(5).mean(), base.rolling(22).mean(), base.rolling(66).mean()]
    z = PARAMS["har_intercept"] + PARAMS["har_adj"]
    for b, x in zip(PARAMS["har_coef"], comps):
        z = z + b * np.log(x.clip(lower=1e-10))
    return np.sqrt(np.exp(z) * 252)


def target_exposure(close: pd.Series, target_vol: float = DEFAULT_TARGET_VOL,
                    band: float = REBALANCE_BAND) -> pd.Series:
    """Ποσοστό του κεφαλαίου σε μετοχή (0–100%), με περιθώριο ανοχής για λιγότερες κινήσεις.
    Κρύπτο: στόχος 2× και μόνο πάνω από τον ΚΜΟ 200 (RESEARCH.md §16)."""
    raw = (target_vol / ewma_vol(close)).clip(0, 1).fillna(0)
    if CR.is_24_7(close.index):
        trend = (close > close.rolling(CR.TREND_N, min_periods=100).mean()).astype(float)
        raw = (CR.TV_MULT * target_vol / ewma_vol(close)).clip(0, 1).fillna(0) * trend
    raw = raw.to_numpy()
    out, cur = np.zeros(len(raw)), 0.0
    for i, t in enumerate(raw):
        if abs(t - cur) >= band:
            cur = t
        out[i] = cur
    return pd.Series(out, index=close.index)


def vol_ratio(d: pd.DataFrame) -> pd.Series:
    """Μεταβλητότητα 20 ημερών / διάμεσος έτους (>1 = η μεταβλητότητα ανεβαίνει)."""
    v20 = d.Close.pct_change().rolling(20).std() * np.sqrt(252)
    return (v20 / v20.rolling(252, min_periods=60).median()).fillna(1).clip(0.2, 5)


def range_quantiles(vr_now: float) -> list:
    """Ποσοστημόρια εύρους ανάλογα με το καθεστώς μεταβλητότητας (πέφτει / κανονική / ανεβαίνει)."""
    lo, hi = PARAMS["vr_edges"]
    g = "0" if vr_now < lo else "2" if vr_now >= hi else "1"
    return PARAMS["range_q_by_vr"][g]


def drop_risk(d: pd.DataFrame, hv: pd.Series | None = None) -> float:
    vr = vol_ratio(d)
    h52 = T.high_52w(d)
    if hv is not None and np.isfinite(hv.iloc[-1]):
        a, b, c = PARAMS["risk_coef"]
        z = a * np.log(hv.iloc[-1]) + b * np.log(vr.iloc[-1]) + c * h52.iloc[-1] + PARAMS["risk_const"]
    else:
        vol = ewma_vol(d.Close) * np.sqrt(252 / ann_days(d.index))    # το μοντέλο εκπαιδεύτηκε σε κλίμακα 252
        z = (RISK_COEF["log_vol"] * np.log(vol.iloc[-1]) + RISK_COEF["log_volratio"] * np.log(vr.iloc[-1])
             + RISK_COEF["high52"] * h52.iloc[-1] + RISK_COEF["const"])
    return float(1 / (1 + np.exp(-z)))


def risk_text(p: float) -> str:
    """Πάνω από 40% η ακρίβεια πέφτει στους ελέγχους – δείχνουμε «>40%» αντί για ψευδή ακρίβεια."""
    return ">40%" if p > 0.40 else f"{p:.0%}"


def risk_label(p: float) -> str:
    return "🟢 Χαμηλός" if p < 0.10 else "🟡 Μέτριος" if p < 0.20 else "🟠 Υψηλός" if p < 0.35 else "🔴 Πολύ υψηλός"


def backtest_exposure(d: pd.DataFrame, target_vol: float = DEFAULT_TARGET_VOL, cost: float = 0.001,
                      start: int = 60) -> dict:
    A = ann_days(d.index)
    e = target_exposure(d.Close, target_vol).shift(1).fillna(0)
    r = d.Close.pct_change().fillna(0)
    net = (r * e - e.diff().abs().fillna(0) * cost).iloc[start:]
    r = r.iloc[start:]
    eq, hold = (1 + net).cumprod(), (1 + r).cumprod()
    yrs = max(len(net) / A, 1e-9)
    sh = lambda x: float(np.sqrt(A) * x.mean() / x.std()) if x.std() > 0 else 0.0
    return dict(equity=eq, hold=hold, strategy=float(eq.iloc[-1] - 1), buy_hold=float(hold.iloc[-1] - 1),
                cagr=float(eq.iloc[-1] ** (1 / yrs) - 1), cagr_hold=float(hold.iloc[-1] ** (1 / yrs) - 1),
                sharpe=sh(net), sharpe_hold=sh(r),
                max_dd=float((eq / eq.cummax() - 1).min()), max_dd_hold=float((hold / hold.cummax() - 1).min()),
                vol=float(net.std() * np.sqrt(A)), vol_hold=float(r.std() * np.sqrt(A)),
                changes=int((e.diff().abs().iloc[start:] > 0).sum()))


def forecast(d: pd.DataFrame, target_vol: float = DEFAULT_TARGET_VOL) -> dict:
    """Πλήρης πρόγνωση για την τελευταία ημέρα του d (OHLCV)."""
    c = d.Close
    px = float(c.iloc[-1])
    is_cr = CR.is_24_7(d.index)
    A = ann_days(d.index)
    hv = None if is_cr else har_vol(d)            # HAR εκπαιδεύτηκε σε μετοχές → στα κρύπτο EWMA (ελεγμένο)
    use_har = hv is not None and np.isfinite(hv.iloc[-1])
    vol = float(hv.iloc[-1]) if use_har else float(ewma_vol(c).iloc[-1])
    s = vol * np.sqrt(HORIZON / A)
    vr_now = float(vol_ratio(d).iloc[-1])
    if is_cr:
        q = CR.RANGE_Q
        rng = {"95": (px * np.exp(q[0] * s), px * np.exp(q[3] * s)), "68": (px * np.exp(q[1] * s), px * np.exp(q[2] * s))}
    elif use_har:                                   # ασύμμετρο εύρος, ανάλογα με το καθεστώς μεταβλητότητας
        q = range_quantiles(vr_now)
        rng = {"95": (px * np.exp(q[0] * s), px * np.exp(q[3] * s)), "68": (px * np.exp(q[1] * s), px * np.exp(q[2] * s))}
    else:
        rng = {lvl: (px * np.exp(-k * s), px * np.exp(k * s)) for lvl, k in (("68", K68), ("95", K95))}
    risk = drop_risk(d, hv if use_har else None)

    expo = target_exposure(c, target_vol)
    now, prev = float(expo.iloc[-1]), float(expo.iloc[-2]) if len(expo) > 1 else 0.0
    changed_on = expo.index[expo.diff().fillna(0) != 0]
    last_change = changed_on[-1] if len(changed_on) else expo.index[0]
    before = float(expo.loc[:last_change].iloc[-2]) if len(expo.loc[:last_change]) > 1 else 0.0
    if now > prev:
        action = "🟢 ΑΥΞΗΣΗ θέσης"
    elif now < prev:
        action = "🔴 ΜΕΙΩΣΗ θέσης"
    else:
        action = "⚪ ΔΙΑΤΗΡΗΣΗ"

    fwd = c.shift(-HORIZON) / c - 1
    base_up = float((fwd.dropna() > 0).mean()) if fwd.notna().sum() > 50 else float("nan")

    S = T.compute_all(d)
    last = S.iloc[-1]
    rows = []
    for t in T.CATALOG:
        ev = EVIDENCE.get(t.key, {"grade": "none", "text": ""})
        rows.append(dict(key=t.key, theory=t.name, family=t.family, source=t.source, score=int(last[t.key]),
                         grade=ev["grade"], evidence=ev["text"]))
    fam = {}
    for r in rows:
        fam.setdefault(r["family"], []).append(r["score"])
    family_mean = {f: float(np.mean(v)) for f, v in fam.items()}
    risk_theories = [r["score"] for r in rows if r["grade"] == "risk"]

    return dict(
        price=px, date=str(d.index[-1].date()), vol=vol, horizon=HORIZON,
        range68=rng["68"], range95=rng["95"],
        drop_risk=risk, drop_risk_label=risk_label(risk),
        vol_model="EWMA (κρύπτο)" if is_cr else "HAR-RV" if use_har else "EWMA",
        range_q=q if (use_har or is_cr) else [-K95, -K68, K68, K95], vol_ratio=vr_now, crypto=is_cr,
        base_up=base_up,
        exposure=now, exposure_prev=prev, exposure_before_change=before,
        last_change=str(last_change.date()), action=action, target_vol=target_vol,
        theories=rows, family_mean=family_mean,
        risk_consensus=float(np.mean(risk_theories)) if risk_theories else 0.0,
        n_theories=len(rows),
    )


def explain(fc: dict) -> list[str]:
    """Σύντομη εξήγηση σε απλά ελληνικά."""
    lo68, hi68 = fc["range68"]
    lo95, hi95 = fc["range95"]
    out = [
        f"Μεταβλητότητα: {fc['vol']:.0%} ετησίως.",
        f"Σε {fc['horizon']} ημέρες η τιμή αναμένεται μεταξύ {lo68:,.2f} και {hi68:,.2f} με πιθανότητα ~68%, "
        f"και μεταξύ {lo95:,.2f} και {hi95:,.2f} με πιθανότητα ~95%.",
        f"Κίνδυνος πτώσης πάνω από 10% μέσα σε {fc['horizon']} ημέρες: {risk_text(fc['drop_risk'])} ({fc['drop_risk_label']}).",
        f"Προτεινόμενη θέση με στόχο ρίσκου {fc['target_vol']:.0%}: {fc['exposure']:.0%} του ποσού που "
        f"θα επένδυες σε αυτή τη μετοχή ({fc['action']}).",
    ]
    rc = fc["risk_consensus"]
    out.append("Οι θεωρίες που προβλέπουν ρίσκο είναι " +
               ("θετικές: ήρεμο περιβάλλον." if rc > 0.5 else "αρνητικές: αυξημένος κίνδυνος." if rc < -0.5 else "μικτές."))
    if not np.isnan(fc["base_up"]):
        out.append(f"Ιστορικά, η μετοχή ήταν ψηλότερα μετά από {fc['horizon']} ημέρες στο {fc['base_up']:.0%} των περιπτώσεων. "
                   "Η τεχνική ανάλυση δεν βελτίωσε αξιόπιστα αυτή την πιθανότητα στους ελέγχους μας.")
    return out


# =====================================================================
#  Αξιοπιστία της πρόγνωσης για ΤΗ ΣΥΓΚΕΚΡΙΜΕΝΗ μετοχή (στο δικό της ιστορικό)
# =====================================================================
def risk_series(d: pd.DataFrame, hv: pd.Series) -> pd.Series:
    """Ίδιοι τύποι με drop_risk(), για κάθε ημέρα (χωρίς γνώση του μέλλοντος)."""
    a, b, c = PARAMS["risk_coef"]
    z = a * np.log(hv) + b * np.log(vol_ratio(d)) + c * T.high_52w(d) + PARAMS["risk_const"]
    return 1 / (1 + np.exp(-z))


def reliability(d: pd.DataFrame, years: int = 5) -> dict | None:
    """Πόσο καλά θα είχε δουλέψει η πρόγνωση σε αυτή τη μετοχή τα τελευταία `years` χρόνια."""
    is_cr = CR.is_24_7(d.index)
    A = ann_days(d.index)
    hv = ewma_vol(d.Close) if is_cr else har_vol(d)
    if hv is None or len(d) < 400:
        return None
    c = d.Close
    s = hv * np.sqrt(HORIZON / A)
    vr = vol_ratio(d)
    if is_cr:
        Q = np.tile(CR.RANGE_Q, (len(d), 1))
        v252 = hv * np.sqrt(252 / A)
        risk = 1 / (1 + np.exp(-(RISK_COEF["log_vol"] * np.log(v252) + RISK_COEF["log_volratio"] * np.log(vr)
                                 + RISK_COEF["high52"] * T.high_52w(d) + RISK_COEF["const"])))
    else:
        lo, hi = PARAMS["vr_edges"]
        g = np.where(vr < lo, "0", np.where(vr >= hi, "2", "1"))
        Q = np.vstack([PARAMS["range_q_by_vr"][k] for k in g])
        risk = risk_series(d, hv)
    z = np.log(c.shift(-HORIZON) / c) / s
    drop = (c[::-1].rolling(HORIZON).min()[::-1].shift(-1) / c - 1 < -0.10).astype(float)
    X = pd.DataFrame({"z": z, "lo95": Q[:, 0], "lo68": Q[:, 1], "hi68": Q[:, 2], "hi95": Q[:, 3],
                      "risk": risk, "drop": drop}, index=d.index).iloc[300:]
    X = X[X.index >= X.index[-1] - pd.DateOffset(years=years)].dropna()
    if len(X) < 120:
        return None
    in68 = ((X.z > X.lo68) & (X.z < X.hi68)).mean()
    in95 = ((X.z > X.lo95) & (X.z < X.hi95)).mean()
    n_ev = int(X["drop"].sum())
    auc = float("nan")
    if 10 <= n_ev <= len(X) - 10:
        r = X.risk.rank()
        auc = float((r[X["drop"] == 1].sum() - n_ev * (n_ev + 1) / 2) / (n_ev * (len(X) - n_ev)))
    grade = "🟢 Καλή" if in95 >= 0.92 and in68 >= 0.60 else "🟡 Μέτρια" if in95 >= 0.88 else "🔴 Χαμηλή"
    return dict(n=len(X), years=round(len(X) / A, 1), in68=float(in68), in95=float(in95),
                risk_pred=float(X.risk.mean()), risk_real=float(X["drop"].mean()), auc=auc, events=n_ev, grade=grade)
