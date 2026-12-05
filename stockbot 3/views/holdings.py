
import pandas as pd
import plotly.express as px
import streamlit as st

import analysis as A
import db
import forecast as F
import ranking as K
from exchanges import EXCHANGES, label
from holdings_io import parse_holdings, read_table
import fees as Fe
import fx
from prefs import broker_for_user

user = st.session_state.user
st.title("💼 Οι μετοχές μου")
st.caption("Καταχώρισε τις μετοχές που έχεις αγοράσει (σε οποιαδήποτε χρηματιστηριακή) για να βλέπεις "
           "πρόγνωση, προτεινόμενη θέση και ρίσκο για καθεμία και για όλο το χαρτοφυλάκιο. "
           "Η σελίδα δεν συνδέεται με λογαριασμό συναλλαγών και δεν εκτελεί εντολές.")

RISK = {"Συντηρητικό (15%)": 0.15, "Μέτριο (20%)": 0.20, "Επιθετικό (25%)": 0.25}


@st.cache_data(ttl=60, show_spinner=False)
def load_many(tickers: tuple):
    return K.fetch_many(list(tickers), "5y")


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def earnings(t):
    return A.next_earnings(t)


tab_view, tab_add, tab_import = st.tabs(["Επισκόπηση", "Προσθήκη θέσης", "Εισαγωγή από αρχείο"])

# ------------------------------- προσθήκη -------------------------------
with tab_add:
    with st.form("add_holding", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        t = c1.text_input("Σύμβολο (π.χ. OPAP.AT, AAPL)", key="h_ticker")
        q = c2.number_input("Ποσότητα", min_value=0.0, step=1.0, key="h_qty")
        p = c3.number_input("Μέση τιμή αγοράς", min_value=0.0, step=0.01, format="%.4f", key="h_price")
        c4, c5 = st.columns(2)
        bd = c4.date_input("Ημερομηνία αγοράς", value=None, format="DD/MM/YYYY")
        br = c5.text_input("Χρηματιστηριακή (προαιρετικά)", placeholder="π.χ. Piraeus Securities, IBKR")
        ok = st.form_submit_button("Προσθήκη", type="primary")
    if ok:
        if not t.strip() or q <= 0 or p <= 0:
            st.error("Συμπλήρωσε σύμβολο, ποσότητα και τιμή.")
        else:
            db.add_holding(user["id"], t, q, p, str(bd) if bd else "", br)
            st.success(f"Προστέθηκε το {t.upper()}.")
            st.cache_data.clear()

# ------------------------------- εισαγωγή -------------------------------
with tab_import:
    st.markdown("Ανέβασε το αρχείο **θέσεων** ή **συναλλαγών** που βγάζει η χρηματιστηριακή σου (CSV ή Excel). "
                "Αναγνωρίζονται στήλες όπως *Σύμβολο/Ticker*, *Ποσότητα/Quantity/No. of shares*, "
                "*Τιμή/Price/Average price*. Σε αρχεία συναλλαγών, οι αγορές και οι πωλήσεις συμψηφίζονται.")
    ex_opts = ["Τα σύμβολα έχουν ήδη κατάληξη"] + [label(e) for e in EXCHANGES if e.suffix]
    ex = st.selectbox("Χρηματιστήριο για σύμβολα χωρίς κατάληξη", ex_opts, index=1)
    suffix = "" if ex == ex_opts[0] else [e.suffix for e in EXCHANGES if e.suffix][ex_opts.index(ex) - 1]
    up = st.file_uploader("Αρχείο", type=["csv", "xlsx", "xls", "txt"])
    if up:
        try:
            parsed = parse_holdings(read_table(up.getvalue(), up.name), suffix)
            st.dataframe(parsed, hide_index=True, width="stretch")
            mode = st.radio("Τι να γίνει με τις υπάρχουσες θέσεις;", ["Αντικατάσταση", "Προσθήκη"], horizontal=True)
            if st.button(f"Εισαγωγή {len(parsed)} θέσεων", type="primary", disabled=parsed.empty):
                if mode == "Αντικατάσταση":
                    for h in db.list_holdings(user["id"]):
                        db.delete_holding(user["id"], h["id"])
                for r in parsed.itertuples():
                    db.add_holding(user["id"], r.ticker, r.quantity, r.avg_price, broker=up.name)
                st.cache_data.clear()
                st.success("Η εισαγωγή ολοκληρώθηκε.")
                st.rerun()
        except Exception as e:
            st.error(str(e))

# ------------------------------- επισκόπηση -------------------------------
with tab_view:
    H = db.list_holdings(user["id"])
    if not H:
        st.info("Δεν έχεις καταχωρίσει ακόμα μετοχές. Πρόσθεσέ τες χειροκίνητα ή εισήγαγε το αρχείο της "
                "χρηματιστηριακής σου.")
        st.stop()
    import forecast as _F
    import legal
    if legal.public_mode():
        tv = _F.DEFAULT_TARGET_VOL
    else:
        risk_choice = st.segmented_control("Προφίλ ρίσκου", list(RISK), default="Μέτριο (20%)") or "Μέτριο (20%)"
        tv = RISK[risk_choice]
    st.caption(legal.disclosure())
    with st.spinner("Φόρτωση τιμών…"):
        data = load_many(tuple(sorted({h["ticker"] for h in H})))
    my_broker = broker_for_user(user["id"])
    rates = fx.rates_to_eur([fx.currency_of(h["ticker"]) for h in H])
    rows, values = [], {}
    for h in H:
        d = data.get(h["ticker"])
        if d is None:
            rows.append({"id": h["id"], "Μετοχή": h["ticker"], "Ενέργεια": "❌ χωρίς δεδομένα"})
            continue
        fc = F.forecast(d, tv)
        db.log_forecast(h["ticker"], fc)
        stale = (pd.Timestamp.today().normalize() - pd.Timestamp(fc["date"])).days > 7
        px_ = fc["price"]
        ccy = fx.currency_of(h["ticker"])
        val_local = px_ * h["quantity"]
        val = fx.to_eur(val_local, ccy, rates)                       # όλα τα σύνολα σε €
        cost_eur = fx.to_eur(h["avg_price"] * h["quantity"], ccy, rates)
        values[h["ticker"]] = values.get(h["ticker"], 0) + val
        e = earnings(h["ticker"])
        days_to = (pd.Timestamp(e) - pd.Timestamp.today().normalize()).days if e else None
        rows.append({"id": h["id"], "Μετοχή": h["ticker"], "Νόμισμα": ccy, "Ποσότητα": h["quantity"],
                     "Τιμή αγοράς": h["avg_price"], "Τιμή τώρα": px_, "Αξία": val, "_cost_eur": cost_eur,
                     "Κέρδος/ζημιά": val - cost_eur,
                     "Απόδοση": px_ / h["avg_price"] - 1,
                     "Προτ. θέση": fc["exposure"], "Ενέργεια": fc["action"],
                     "Κίνδυνος πτώσης": fc["drop_risk"],
                     "Εύρος 20ημ. (95%)": f"{fc['range95'][0]:,.2f} – {fc['range95'][1]:,.2f}",
                     "Αποτελέσματα": ("⚠️ παλιά δεδομένα" if stale else
                                      f"σε {days_to} ημ." if days_to is not None and days_to <= 30 else ""),
                     "Κόστος πώλησης": ((Fe.trade_cost(my_broker, Fe.market_of(h["ticker"]), val, "sell", px_) or {}).get("total")
                                        if my_broker else None)})
    T = pd.DataFrame(rows)
    ok_rows = T.dropna(subset=["Αξία"]) if "Αξία" in T else T.iloc[0:0]
    total = ok_rows["Αξία"].sum() if len(ok_rows) else 0
    cost = ok_rows["_cost_eur"].sum() if len(ok_rows) else 0
    pr = K.portfolio_risk(data, values) if values else {}

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Αξία χαρτοφυλακίου", f"{total:,.2f} €")
    m2.metric("Κέρδος/ζημιά", f"{total - cost:+,.2f} €", f"{(total / cost - 1) if cost else 0:+.1%}")
    if pr:
        m3.metric("Μεταβλητότητα χαρτοφυλακίου", f"{pr['vol']:.0%}", "ετησίως", delta_color="off", delta_arrow="off")
        m4.metric("Εύρος 20 ημερών (95%)", f"{pr['range95'][0] / total - 1:+.0%} / {pr['range95'][1] / total - 1:+.0%}",
                  f"{pr['range95'][0]:,.0f} – {pr['range95'][1]:,.0f} €", delta_color="off", delta_arrow="off")

    if len(ok_rows):
        ok_rows = ok_rows.assign(Βάρος=ok_rows["Αξία"] / total)
    st.dataframe(
        (ok_rows if len(ok_rows) else T).drop(columns=["id", "_cost_eur"], errors="ignore"), hide_index=True, width="stretch",
        column_config={
            "Τιμή αγοράς": st.column_config.NumberColumn(format="%.2f"),
            "Τιμή τώρα": st.column_config.NumberColumn(format="%.2f"),
            "Αξία": st.column_config.NumberColumn("Αξία (€)", format="%.2f €"),
            "Κέρδος/ζημιά": st.column_config.NumberColumn("Κέρδος/ζημιά (€)", format="%+.2f €",
                                                        help="Σε ευρώ με τη σημερινή ισοτιμία και για την αγορά και για την τιμή· δεν περιλαμβάνει τη μεταβολή της ισοτιμίας από την ημέρα αγοράς"),
            "Απόδοση": st.column_config.NumberColumn(format="percent"),
            "Βάρος": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
            "Προτ. θέση": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1,
                                                         help="Τι ποσοστό της κανονικής σου θέσης να κρατάς τώρα"),
            "Κόστος πώλησης": st.column_config.NumberColumn(format="%.2f €",
                                                          help="Εκτίμηση με τη χρηματιστηριακή σου (Λογαριασμός), με φόρους/τέλη"),
            "Κίνδυνος πτώσης": st.column_config.NumberColumn(format="percent",
                                                           help="Πιθανότητα πτώσης >10% μέσα σε 20 ημέρες"),
        })
    if len({fx.base(c)[0] for c in ok_rows.get("Νόμισμα", [])}) > 1:
        st.caption("💱 Τα σύνολα είναι σε ευρώ με τη σημερινή ισοτιμία. Οι τιμές ανά μετοχή είναι στο νόμισμά της "
                   "(Λονδίνο σε πένες, Τελ Αβίβ σε αγκορότ, Γιοχάνεσμπουργκ σε σεντς).")
    if not my_broker:
        st.caption("💶 Όρισε τη χρηματιστηριακή σου στη σελίδα «Λογαριασμός» για να βλέπεις και το κόστος πώλησης.")
    st.caption("**Προτ. θέση**: με στόχευση μεταβλητότητας, το ποσοστό της κανονικής σου θέσης που ταιριάζει "
               "στο προφίλ ρίσκου σου. Π.χ. 60% σημαίνει «κράτα περίπου τα 6/10 του ποσού που θα είχες κανονικά». "
               "**ΜΕΙΩΣΗ/ΑΥΞΗΣΗ** εμφανίζεται μόνο την ημέρα που αλλάζει (περίπου 12 φορές τον χρόνο).")

    if pr and len(pr["tickers"]) > 1:
        st.markdown("#### Ρίσκο χαρτοφυλακίου")
        r1, r2, r3 = st.columns(3)
        r1.metric("Μέση συσχέτιση", f"{pr['avg_corr']:.2f}", help="Κοντά στο 1 = κινούνται μαζί (λίγη διασπορά)")
        r2.metric("Δείκτης διασποράς", f"{pr['diversification']:.2f}", help="Πόσο μειώνει η διασπορά το ρίσκο (1 = καθόλου)")
        r3.metric("Μεγαλύτερο βάρος", f"{pr['max_weight']:.0%}")
        cc1, cc2 = st.columns(2)
        rc = pd.DataFrame({"Μετοχή": list(pr["weights"]), "Βάρος": list(pr["weights"].values()),
                           "Συνεισφορά στο ρίσκο": [pr["risk_contrib"][t] for t in pr["weights"]]})
        fig = px.bar(rc.melt(id_vars="Μετοχή", var_name="Μέτρο", value_name="Ποσοστό"), x="Μετοχή", y="Ποσοστό",
                     color="Μέτρο", barmode="group", color_discrete_sequence=["#4575b4", "#d73027"])
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), yaxis_tickformat=".0%",
                          legend=dict(orientation="h", y=1.12, title=None), title="Βάρος vs συνεισφορά στο ρίσκο")
        cc1.plotly_chart(fig, width="stretch")
        hm = px.imshow(pr["corr"].round(2), text_auto=True, color_continuous_scale="RdBu_r", zmin=-1, zmax=1,
                       title="Συσχετίσεις (τελευταίο έτος)")
        hm.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10))
        cc2.plotly_chart(hm, width="stretch")
        top = max(pr["risk_contrib"], key=pr["risk_contrib"].get)
        if pr["risk_contrib"][top] > 1.5 * pr["weights"][top] and pr["risk_contrib"][top] > 0.3:
            st.warning(f"Το **{top}** είναι το {pr['weights'][top]:.0%} της αξίας αλλά φέρνει το "
                       f"{pr['risk_contrib'][top]:.0%} του ρίσκου.")
        if pr["avg_corr"] > 0.6:
            st.warning("Οι μετοχές σου κινούνται πολύ μαζί: η διασπορά είναι μικρή.")

    with st.expander("Επεξεργασία / διαγραφή θέσεων"):
        for h in H:
            c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
            c1.markdown(f"**{h['ticker']}**")
            nq = c2.number_input("Ποσότητα", value=float(h["quantity"]), key=f"q{h['id']}", label_visibility="collapsed")
            np_ = c3.number_input("Τιμή", value=float(h["avg_price"]), key=f"p{h['id']}", format="%.4f",
                                  label_visibility="collapsed")
            if c4.button("💾", key=f"s{h['id']}", help="Αποθήκευση"):
                db.update_holding(user["id"], h["id"], quantity=nq, avg_price=np_)
                st.cache_data.clear(); st.rerun()
            if c4.button("🗑️", key=f"d{h['id']}", help="Διαγραφή"):
                db.delete_holding(user["id"], h["id"])
                st.cache_data.clear(); st.rerun()
