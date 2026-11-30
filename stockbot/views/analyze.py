from datetime import date

import streamlit as st

import analysis as A
import db
import crypto as CR
from exchanges import CRYPTO, EXCHANGES, exchange_of, label
import forecast as F
import market as M
import pandas as pd
import plotting as PL
import technicals as TA
from prefs import cost_line

user = st.session_state.user
ALL = "🌍 Όλα τα χρηματιστήρια"


@st.cache_data(ttl=900, show_spinner=False)
def load(ticker, period):
    return A.get_data(ticker, period)


@st.cache_data(ttl=900, show_spinner=False)
def run_forecast(ticker, period, target_vol):
    df, _ = load(ticker, period)
    return F.forecast(df, target_vol), F.backtest_exposure(df, target_vol), F.reliability(df)


@st.cache_data(ttl=300, show_spinner=False)
def intraday_data(ticker, label):
    return M.intraday(ticker, label)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def stats(ticker, _df):
    return M.key_stats(ticker, _df)


@st.cache_data(ttl=1800, show_spinner=False)
def headlines(ticker):
    return M.news(ticker)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def earnings(t):
    return A.next_earnings(t)


@st.cache_data(ttl=3600, show_spinner=False)
def search(q):
    return A.search_ticker(q, max_results=20)


def looks_like_symbol(q: str) -> bool:
    return q.isupper() or "." in q or any(ch.isdigit() for ch in q)


st.title("📊 Ανάλυση μετοχής")

# ------------------------- επιλογή μετοχής -------------------------
c1, c2 = st.columns([2, 3])
_EX = EXCHANGES + [CRYPTO]
ex_labels = [ALL] + [label(e) for e in _EX]
ex_choice = c1.selectbox("Χρηματιστήριο", ex_labels,
                         help="Διάλεξε αγορά για να φιλτράρεις την αναζήτηση, ή άφησε «Όλα». "
                              "Κρυπτονομίσματα: γράψε π.χ. BTC ή ETH (τιμή σε €).")
ex = None if ex_choice == ALL else _EX[ex_labels.index(ex_choice) - 1]

if "open_ticker" in st.session_state:                      # ήρθε από άλλη σελίδα (Αγορές, Προτάσεις…)
    st.session_state["q_input"] = st.session_state.pop("open_ticker")
q = c2.text_input("Εταιρεία ή σύμβολο", key="q_input",
                  placeholder=f"π.χ. {ex.example if ex else 'OPAP.AT, Apple, Siemens'}")

ticker = None
if q.strip():
    q = q.strip()
    if ex is CRYPTO or q.upper() in CR.TESTED or q.upper() in CR.UNTESTED:
        ticker = q.upper() if CR.is_crypto(q.upper()) else q.upper() + "-EUR"
    elif looks_like_symbol(q):
        ticker = q.upper()
        if ex and ex.suffix and "." not in ticker:
            ticker += ex.suffix
    else:
        results = search(q)
        if ex:
            results = [r for r in results if (exchange_of(r[0]).suffix == ex.suffix)
                       and (ex.suffix or "." not in r[0])]
        if not results:
            st.warning("Δεν βρέθηκαν αποτελέσματα. Δοκίμασε άλλο όνομα ή γράψε το σύμβολο.")
        else:
            opts = {f"{s} – {n}  ·  {exchange_of(s).country}": s for s, n, _ in results}
            ticker = opts[st.selectbox(f"Αποτελέσματα ({len(opts)})", list(opts))]

RISK = {"Συντηρητικό (15%)": 0.15, "Μέτριο (20%)": 0.20, "Επιθετικό (25%)": 0.25}
risk_choice = st.segmented_control("Προφίλ ρίσκου", list(RISK), default="Μέτριο (20%)",
                                   help="Στόχος ετήσιας μεταβλητότητας για το μέγεθος θέσης") or "Μέτριο (20%)"
target_vol = RISK[risk_choice]
period = "10y"

if not ticker:
    st.info("Διάλεξε χρηματιστήριο (προαιρετικά) και γράψε όνομα εταιρείας ή σύμβολο.")
    st.stop()

try:
    with st.spinner(f"Φόρτωση {ticker}…"):
        df, name = load(ticker, period)
        fc, bt, rel = run_forecast(ticker, period, target_vol)
except Exception as e:
    st.error(f"Δεν ήταν δυνατή η φόρτωση του {ticker}: {e}")
    st.stop()

db.log_forecast(ticker, fc)
next_e = earnings(ticker)
last = df.iloc[-1]
chg = df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1
exch = exchange_of(ticker)
lo68, hi68 = fc["range68"]
lo95, hi95 = fc["range95"]
ANN = F.ann_days(df.index)

# ------------------------- κεφαλίδα -------------------------
st.subheader(f"{ticker} – {name}")
st.caption(f"{exch.country} · {exch.name} · τελευταίο ολοκληρωμένο κλείσιμο {fc['date']}")
if fc.get("crypto"):
    st.info("🪙 **Κρυπτονόμισμα:** η θέση ακολουθεί τους κανόνες που ελέγχθηκαν για τα κρύπτο: διπλάσιος στόχος ρίσκου "
            "και **0% όταν η τιμή είναι κάτω από τον μέσο όρο 200 ημερών**. Το εύρος είναι φαρδύτερο (παχιές ουρές). "
            "Προτεινόμενο όριο: έως 5–10% του συνολικού σου χαρτοφυλακίου σε κρύπτο." +
            ("" if CR.tested(ticker) else " ⚠️ Οι κανόνες ελέγχθηκαν μόνο σε **BTC και ETH**: για αυτό το νόμισμα δεν υπάρχει "
                                          "απόδειξη και ο κίνδυνος κατάρρευσης είναι πολύ μεγαλύτερος."))
if (date.today() - date.fromisoformat(fc["date"])).days > 7:
    st.warning("⚠️ Τα τελευταία δεδομένα είναι πάνω από μία εβδομάδα παλιά (μετοχή σε αναστολή ή εκτός διαπραγμάτευσης;). "
               "Η πρόγνωση μπορεί να μην ισχύει.")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Τιμή", f"{last.Close:,.2f}", f"{chg:+.2%}")
m2.metric("Προτεινόμενη θέση", f"{fc['exposure']:.0%}", fc["action"], delta_color="off", delta_arrow="off",
          help="Ποσοστό του ποσού που θα επένδυες εδώ, ώστε το ρίσκο να μένει στο προφίλ σου. "
               "Αυτή είναι η απόφαση της εφαρμογής (ελεγμένη σε δεδομένα που δεν είχε δει).")
m3.metric("Κίνδυνος πτώσης >10% (20 ημ.)", F.risk_text(fc['drop_risk']), fc["drop_risk_label"], delta_color="off", delta_arrow="off")
m4.metric("Μεταβλητότητα", f"{fc['vol']:.0%}", "ετησίως", delta_color="off", delta_arrow="off")
if next_e and (pd_days := (next_e - date.today()).days) <= 30:
    st.warning(f"📅 Ανακοίνωση αποτελεσμάτων σε {pd_days} ημέρες ({next_e:%d/%m}). Γύρω από τα αποτελέσματα "
               "οι κινήσεις είναι συχνά μεγαλύτερες από το εύρος της πρόγνωσης.")
_cl = cost_line(user["id"], ticker, 1000.0, float(last.Close))
if _cl:
    st.caption("💶 " + _cl + " · σύγκριση όλων στη σελίδα «Προμήθειες»")

tab_chart, tab_tech, tab_fc, tab_news = st.tabs(["📈 Διάγραμμα", "🧭 Τεχνική περίληψη", "🔮 Πρόγνωση & θέση",
                                                 "📰 Εταιρεία & ειδήσεις"])

# ------------------------- διάγραμμα -------------------------
with tab_chart:
    k1, k2, k3 = st.columns([3, 2, 1])
    interval = k1.segmented_control("Διάστημα κεριού", list(M.INTERVALS), default="Ημέρα", key="iv") or "Ημέρα"
    kind = k2.selectbox("Τύπος", PL.KINDS, key="kind")
    log = k3.toggle("Λογαριθμική", key="log")
    intraday = isinstance(M.INTERVALS[interval], tuple)
    k4, k5, k6 = st.columns([3, 3, 2])
    overlays = k4.multiselect("Δείκτες στην τιμή", PL.OVERLAYS, default=["SMA 50", "SMA 200", "Πρόγνωση 20 ημ."],
                              key="ovl")
    panels = k5.multiselect("Πάνελ κάτω", PL.PANELS, default=["Όγκος", "Προτεινόμενη θέση"], key="pnl")
    WIN = {"3Μ": 0.25, "6Μ": 0.5, "1Ε": 1, "2Ε": 2, "5Ε": 5, "Όλα": None}
    win_lab = k6.selectbox("Εύρος", list(WIN), index=2, key="win", disabled=intraday)
    try:
        if intraday:
            cdf = intraday_data(ticker, interval)
            window = None
        elif M.INTERVALS[interval] in ("W", "ME"):
            cdf = TA.resample(df, M.INTERVALS[interval])
            window = None if WIN[win_lab] is None else max(int(WIN[win_lab] * (52 if interval == "Εβδομάδα" else 12)), 12)
        else:
            cdf = df
            window = None if WIN[win_lab] is None else int(WIN[win_lab] * ANN)
        fig = PL.pro_chart(cdf, ticker, fc if interval == "Ημέρα" else None, kind, overlays, panels, log,
                           intraday, window, crypto=bool(fc.get("crypto")))
        st.plotly_chart(fig, width="stretch", config=PL.CHART_CONFIG)
        st.caption("🖱️ Σύρε για μετακίνηση, ροδέλα για zoom, διπλό κλικ για επαναφορά. Εργαλεία σχεδίασης (γραμμές τάσης, "
                   "ορθογώνια) πάνω δεξιά στο διάγραμμα." +
                   (" Ενδοημερήσια: το τελευταίο κερί είναι ζωντανό· η πρόγνωση και η θέση βγαίνουν μόνο από ημερήσια."
                    if intraday else ""))
    except Exception as e:
        st.error(f"Δεν ήταν δυνατή η δημιουργία του διαγράμματος: {e}")
        fig = PL.pro_chart(df, ticker, fc, window=ANN)

    ks = stats(ticker, df)
    st.markdown("#### Βασικά στοιχεία")
    left, right = st.columns(2)
    left.dataframe(pd.DataFrame({"": ["Προηγ. κλείσιμο", "Εύρος ημέρας", "Εύρος 52 εβδομάδων", "Όγκος",
                                      "Μέσος όγκος (3 μήνες)"],
                                 " ": [f"{ks['Προηγ. κλείσιμο']:,.2f}", "{:,.2f} – {:,.2f}".format(*ks["Εύρος ημέρας"]),
                                       "{:,.2f} – {:,.2f}".format(*ks["Εύρος 52 εβδ."]), M.fmt_big(ks["Όγκος"]),
                                       M.fmt_big(ks["Μέσος όγκος (3μ)"])]}),
                   hide_index=True, width="stretch")
    perf = pd.DataFrame({"Απόδοση": list(ks["Απόδοση"]), "%": list(ks["Απόδοση"].values())})
    right.dataframe(perf.style.map(lambda v: f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777777'}",
                                   subset=["%"]).format({"%": "{:+.1%}"}, na_rep="–"),
                    hide_index=True, width="stretch")

# ------------------------- τεχνική περίληψη -------------------------
with tab_tech:
    st.caption("Σε στυλ «πίνακα σημάτων»: πόσοι κινητοί μέσοι και ταλαντωτές δείχνουν αγορά ή πώληση. "
               "⚠️ **Ενημερωτικό:** στους ελέγχους μας (39 θεωρίες, 2014–2026) τέτοια σήματα **δεν προέβλεψαν** "
               "την κατεύθυνση. Η απόφαση της εφαρμογής είναι η **Προτεινόμενη θέση**.")
    frames = {"Ημέρα": df, "Εβδομάδα": TA.resample(df, "W"), "Μήνας": TA.resample(df, "ME")}
    try:
        frames = {"1 ώρα": intraday_data(ticker, "1 ώρα"), **frames}
    except Exception:
        pass
    summ = {k: TA.summary(v) for k, v in frames.items()}
    summ = {k: v for k, v in summ.items() if v}
    st.dataframe([{"Διάστημα": k, "Κινητοί μέσοι": f"{v['ma']['label']} ({v['ma']['buy']}↑/{v['ma']['sell']}↓)",
                   "Ταλαντωτές": f"{v['osc']['label']} ({v['osc']['buy']}↑/{v['osc']['sell']}↓/{v['osc']['neutral']}–)",
                   "Σύνοψη": v["label"]} for k, v in summ.items()], hide_index=True, width="stretch")
    tf = st.segmented_control("Λεπτομέρειες για", list(summ), default="Ημέρα" if "Ημέρα" in summ else None,
                              key="tf") or next(iter(summ))
    sm = summ[tf]
    g1, g2, g3 = st.columns(3)
    g1.plotly_chart(PL.gauge(sm["ma"]["score"], "Κινητοί μέσοι"), width="stretch", config={"displayModeBar": False})
    g2.plotly_chart(PL.gauge(sm["score"], "Σύνοψη"), width="stretch", config={"displayModeBar": False})
    g3.plotly_chart(PL.gauge(sm["osc"]["score"], "Ταλαντωτές"), width="stretch", config={"displayModeBar": False})
    sig_col = lambda v: f"color: {'#1a9850' if v == TA.BUY else '#d73027' if v == TA.SELL else '#777777'}"
    t1, t2 = st.columns(2)
    with t1:
        st.markdown("**Κινητοί μέσοι**")
        mdf = pd.DataFrame(sm["ma"]["rows"]).rename(columns={"name": "Δείκτης", "value": "Τιμή", "signal": "Σήμα"})
        st.dataframe(mdf.style.map(sig_col, subset=["Σήμα"]).format({"Τιμή": "{:,.2f}"}), hide_index=True,
                     width="stretch")
    with t2:
        st.markdown("**Ταλαντωτές**")
        odf = pd.DataFrame(sm["osc"]["rows"]).rename(columns={"name": "Δείκτης", "value": "Τιμή", "signal": "Σήμα"})
        st.dataframe(odf.style.map(sig_col, subset=["Σήμα"]).format({"Τιμή": "{:,.2f}"}), hide_index=True,
                     width="stretch")
    st.markdown("**Σημεία στήριξης / αντίστασης (pivot)** – από το προηγούμενο ολοκληρωμένο κερί")
    st.dataframe(TA.pivots(frames[tf]).style.format("{:,.2f}", na_rep="–"), width="stretch")
    st.markdown("**Σχηματισμοί κεριών** (τελευταία 15 κεριά)")
    pats = TA.patterns(frames[tf])
    if pats:
        P = pd.DataFrame(pats).rename(columns={"date": "Ημερομηνία", "pattern": "Σχηματισμός", "signal": "Ένδειξη"})
        P["Ημερομηνία"] = P["Ημερομηνία"].dt.strftime("%d/%m/%Y %H:%M" if tf == "1 ώρα" else "%d/%m/%Y")
        st.dataframe(P.style.map(lambda v: f"color: {'#1a9850' if v == TA.UPS else '#d73027' if v == TA.DOWNS else '#777777'}",
                                 subset=["Ένδειξη"]), hide_index=True, width="stretch")
    else:
        st.caption("Κανένας κλασικός σχηματισμός στα τελευταία κεριά.")

    st.markdown(f"#### 📚 Οι {fc['n_theories']} θεωρίες της έρευνας")
    fam_cols = st.columns(len(fc["family_mean"]))
    for col, (fam, v) in zip(fam_cols, fc["family_mean"].items()):
        col.metric(fam, f"{v:+.1f}", "ανοδικά" if v > 0.3 else "καθοδικά" if v < -0.3 else "ουδέτερα", delta_color="off",
                   delta_arrow="off")
    show = st.segmented_control("Εμφάνιση", ["Με αποδεδειγμένη αξία", "Όλες"], default="Με αποδεδειγμένη αξία") \
        or "Με αποδεδειγμένη αξία"
    for fam in fc["family_mean"]:
        rows = [r for r in fc["theories"] if r["family"] == fam and (show == "Όλες" or r["grade"] in ("risk", "edge"))]
        if not rows:
            continue
        with st.expander(f"{fam} ({len(rows)})", expanded=(fam == "Τάση")):
            for r in rows:
                icon = {2: "🟩🟩", 1: "🟩", 0: "⬜", -1: "🟥", -2: "🟥🟥"}[max(-2, min(2, r["score"]))]
                st.markdown(f"{icon} **{r['theory']}** `{r['score']:+d}` · {F.GRADE_LABEL[r['grade']]}  \n"
                            f"<small>{r['source']} — {r['evidence']}</small>", unsafe_allow_html=True)
    st.caption("🛡️ = ιστορικά προέβλεπε αυξημένο ρίσκο όταν ήταν αρνητική · 🎯 = μικρό αλλά σταθερό "
               "βραχυπρόθεσμο πλεονέκτημα · Οι υπόλοιπες δεν έδειξαν προβλεπτική αξία στους ελέγχους μας.")

# ------------------------- πρόγνωση -------------------------
with tab_fc:
    st.markdown("#### 🔮 Πρόγνωση 20 ημερών")
    p1, p2, p3 = st.columns(3)
    p1.metric("Εύρος 68%", f"{lo68:,.2f} – {hi68:,.2f}")
    p2.metric("Εύρος 95%", f"{lo95:,.2f} – {hi95:,.2f}")
    p3.metric("Ιστορικά ψηλότερα σε 20 ημ.", f"{fc['base_up']:.0%}" if fc["base_up"] == fc["base_up"] else "–",
              help="Πόσο συχνά, στο ιστορικό της μετοχής, η τιμή ήταν ψηλότερα μετά από 20 ημέρες.")
    for line_ in F.explain(fc):
        st.markdown(f"- {line_}")
    st.caption("Το εύρος και ο κίνδυνος ελέγχθηκαν σε δεδομένα 2014–2026 που το μοντέλο δεν είχε δει, και βγήκαν "
               "ακριβή. Η **κατεύθυνση** όμως δεν προβλέπεται αξιόπιστα από καμία θεωρία τεχνικής ανάλυσης.")
    if rel:
        st.markdown(f"#### Πόσο αξιόπιστη ήταν η πρόγνωση εδώ: {rel['grade']}")
        r1, r2, r3 = st.columns(3)
        r1.metric("Εντός εύρους 68%", f"{rel['in68']:.0%}", "στόχος 68%", delta_color="off", delta_arrow="off")
        r2.metric("Εντός εύρους 95%", f"{rel['in95']:.0%}", "στόχος 95%", delta_color="off", delta_arrow="off")
        r3.metric("Πτώσεις >10%: προβλέφθηκαν / έγιναν", f"{rel['risk_pred']:.0%} / {rel['risk_real']:.0%}",
                  f"AUC {rel['auc']:.2f}" if rel["auc"] == rel["auc"] else f"{rel['events']} γεγονότα",
                  delta_color="off", delta_arrow="off")
        st.caption(f"Υπολογισμός στο δικό της ιστορικό ({rel['years']} έτη, {rel['n']} ημέρες), με τους ίδιους κανόνες που "
                   "τρέχουν τώρα. Αν η αξιοπιστία είναι χαμηλή, βάλε μεγαλύτερο περιθώριο ασφαλείας.")
    st.markdown("#### Πώς θα είχε πάει η προτεινόμενη θέση (backtest)")
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Ετήσια απόδοση", f"{bt['cagr']:+.1%}", f"κράτηση {bt['cagr_hold']:+.1%}", delta_color="off", delta_arrow="off")
    b2.metric("Μέγ. πτώση", f"{bt['max_dd']:.1%}", f"κράτηση {bt['max_dd_hold']:.1%}", delta_color="off", delta_arrow="off")
    b3.metric("Sharpe", f"{bt['sharpe']:.2f}", f"κράτηση {bt['sharpe_hold']:.2f}", delta_color="off", delta_arrow="off")
    b4.metric("Αλλαγές θέσης", bt["changes"])
    st.line_chart({"Προτεινόμενη θέση": bt["equity"], "Αγορά & κράτηση": bt["hold"]}, height=250)
    st.caption("Με προμήθεια 0,1% ανά αλλαγή. Τα μετρητά εκτός αγοράς υπολογίζονται με 0% τόκο. "
               "Οι αποδόσεις του παρελθόντος δεν εγγυώνται τις μελλοντικές.")

# ------------------------- εταιρεία & ειδήσεις -------------------------
with tab_news:
    fund = ks.get("Θεμελιώδη", {})
    if fund:
        f_cols = st.columns(4)
        items = [(k, v) for k, v in fund.items() if k not in ("Περιγραφή", "Ιστοσελίδα")]
        for i, (k, v) in enumerate(items):
            if k == "Κεφαλαιοποίηση":
                v = M.fmt_big(v)
            elif k == "Μερισματική απόδοση":
                v = f"{v:.2f}%" if v > 1 else f"{v:.2%}"
            elif isinstance(v, float):
                v = f"{v:,.2f}"
            f_cols[i % 4].metric(k, v)
        if fund.get("Περιγραφή"):
            with st.expander("Για την εταιρεία"):
                st.write(fund["Περιγραφή"])
                if fund.get("Ιστοσελίδα"):
                    st.markdown(f"[{fund['Ιστοσελίδα']}]({fund['Ιστοσελίδα']})")
    else:
        st.caption("Δεν υπάρχουν θεμελιώδη στοιχεία για αυτό το σύμβολο.")
    st.markdown("#### 📰 Τελευταίες ειδήσεις")
    nw = headlines(ticker)
    if not nw:
        st.caption("Δεν βρέθηκαν ειδήσεις.")
    for n in nw:
        when = f" · {n['when']:%d/%m %H:%M}" if n["when"] is not None and n["when"] == n["when"] else ""
        st.markdown(f"**[{n['title']}]({n['url']})**  \n<small>{n['source']}{when}</small>", unsafe_allow_html=True)

# ------------------------- αποθήκευση -------------------------
st.divider()
st.markdown("#### 💾 Αποθήκευση στο χαρτοφυλάκιο")
with st.form("save", clear_on_submit=True):
    note = st.text_area("Σημείωση (προαιρετικά)", placeholder="π.χ. Να το ξαναδώ μετά τα αποτελέσματα τριμήνου")
    cols = st.columns(2)
    save = cols[0].form_submit_button("Αποθήκευση ανάλυσης", type="primary", width="stretch")
    watch = cols[1].form_submit_button("Προσθήκη στη λίστα παρακολούθησης", width="stretch")
if save:
    db.save_analysis(
        user["id"], ticker=ticker, name=name, exchange=f"{exch.country} – {exch.name}", period=period,
        data_date=fc["date"], price=float(last.Close),
        score=int(round(fc["exposure"] * 100)), decision=f"Θέση {fc['exposure']:.0%} · {fc['action']}",
        verdicts=[{"theory": r["theory"], "score": r["score"], "text": f"{r['source']} — {r['evidence']}"}
                  for r in fc["theories"]],
        backtest={"strategy": bt["strategy"], "buy_hold": bt["buy_hold"], "max_dd": bt["max_dd"],
                  "max_dd_hold": bt["max_dd_hold"], "sharpe": bt["sharpe"], "sharpe_hold": bt["sharpe_hold"],
                  "trades": bt["changes"],
                  "forecast": {"range68": fc["range68"], "range95": fc["range95"], "drop_risk": fc["drop_risk"],
                               "exposure": fc["exposure"], "vol": fc["vol"], "target_vol": target_vol}},
        figure_json=fig.to_json(), note=note)
    st.success(f"Η ανάλυση του {ticker} αποθηκεύτηκε.")
    st.page_link("views/portfolio.py", label="Άνοιγμα αποθηκευμένων αναλύσεων", icon=":material/folder_special:")
if watch:
    db.add_watch(user["id"], ticker)
    st.success(f"Το {ticker} μπήκε στη λίστα παρακολούθησης.")
