"""Η λίστα μου: τιμές, σήματα και ειδοποιήσεις τιμής για ό,τι παρακολουθεί ο χρήστης."""
import pandas as pd
import streamlit as st

import db
import forecast as F
import legal
import market as M
import ranking as K
import technicals as TA

user = st.session_state.user
st.title("⭐ Η λίστα μου")
st.caption("Οι μετοχές και τα κρύπτο που παρακολουθείς, με την τρέχουσα εικόνα τους και ειδοποιήσεις τιμής στο κινητό.")


@st.cache_data(ttl=60, show_spinner=False)
def load(tickers: tuple):
    return K.fetch_many(list(tickers), "2y")


# ------------------------------ προσθήκη ------------------------------
with st.form("add_watch", clear_on_submit=True):
    a1, a2 = st.columns([4, 1])
    new = a1.text_input("Πρόσθεσε σύμβολο", placeholder="π.χ. AAPL, SAP.DE, OPAP.AT, BTC-EUR",
                        label_visibility="collapsed")
    if a2.form_submit_button("➕ Προσθήκη", width="stretch") and new.strip():
        for t in [x.strip().upper() for x in new.replace(";", ",").split(",") if x.strip()]:
            db.add_watch(user["id"], t)
        st.rerun()

wl = db.get_watchlist(user["id"])
if not wl:
    st.info("Η λίστα σου είναι άδεια. Πρόσθεσε σύμβολα παραπάνω ή πάτα «Προσθήκη στη λίστα παρακολούθησης» "
            "στη σελίδα «Ανάλυση».")
else:
    with st.spinner(f"Φόρτωση {len(wl)} συμβόλων…"):
        data = load(tuple(sorted(wl)))
    tv = F.DEFAULT_TARGET_VOL if legal.public_mode() else float(db.get_setting(user["id"], "target_vol", F.DEFAULT_TARGET_VOL))
    q = M.quote_table(data)
    rows = []
    for _, r in q.iterrows():
        d = data[r["Σύμβολο"]]
        fc = F.forecast(d, tv)
        ts = TA.summary(d)
        rows.append({**r.to_dict(), "Προτ. θέση": fc["exposure"], "Κίνδυνος >10%": F.risk_text(fc["drop_risk"]),
                     "Τεχν. σύνοψη": ts.get("label", "–")})
    missing = sorted(set(wl) - set(q["Σύμβολο"] if not q.empty else []))
    if rows:
        T = pd.DataFrame(rows)
        show = T[["Σύμβολο", "Τιμή", "Μεταβολή %", "1 μήνας %", "Τελ. 30 ημέρες", "Προτ. θέση", "Κίνδυνος >10%",
                  "Τεχν. σύνοψη", "Ημερομηνία"]]
        ev = st.dataframe(
            show.style.map(lambda v: f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777777'}",
                           subset=["Μεταβολή %", "1 μήνας %"]),
            hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", key="wl_table",
            column_config={"Τιμή": st.column_config.NumberColumn(format="%.2f"),
                           "Μεταβολή %": st.column_config.NumberColumn(format="percent"),
                           "1 μήνας %": st.column_config.NumberColumn(format="percent"),
                           "Τελ. 30 ημέρες": st.column_config.LineChartColumn(width="small"),
                           "Προτ. θέση": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1,
                                                                         help="Η απόφαση της εφαρμογής")})
        legal.show_disclosure()
        st.caption("Πάτα μια γραμμή για πλήρη ανάλυση. «Προτ. θέση» = η απόφαση της εφαρμογής · «Τεχν. σύνοψη» = "
                   "ενημερωτικό (δεν προέβλεψε την κατεύθυνση στους ελέγχους μας).")
        if ev and ev.selection.rows:
            st.session_state.open_ticker = T.iloc[ev.selection.rows[0]]["Σύμβολο"]
            st.switch_page("views/analyze.py")
    if missing:
        st.warning("Δεν βρέθηκαν δεδομένα για: " + ", ".join(missing))
    with st.expander("Αφαίρεση από τη λίστα"):
        rm = st.multiselect("Σύμβολα", wl, key="wl_rm", placeholder="Διάλεξε σύμβολα…")
        if st.button("Αφαίρεση", disabled=not rm):
            for t in rm:
                db.remove_watch(user["id"], t)
            st.rerun()

# ------------------------------ ειδοποιήσεις τιμής ------------------------------
st.subheader("🔔 Ειδοποιήσεις τιμής και τεχνικών σημάτων")
has_channel = bool(db.get_setting(user["id"], "ntfy_topic") or db.get_setting(user["id"], "telegram_chat_id"))
if not has_channel:
    st.warning("Για να έρχονται στο κινητό, βάλε θέμα ntfy ή Telegram στη σελίδα «Λογαριασμός».")
st.caption("Έλεγχος **κάθε 15 λεπτά** τις ώρες αγοράς. «Πάνω/κάτω από» και RSI: μία ειδοποίηση και μετά "
           "απενεργοποιείται. «Κίνηση ημέρας», διασταυρώσεις και νέα υψηλά/χαμηλά: το πολύ μία φορά τη μέρα, "
           "και μένουν ενεργές.")
t_opts = sorted(set(wl) | {h["ticker"] for h in db.list_holdings(user["id"])})
b1, b2 = st.columns([2, 3])
at = b1.selectbox("Σύμβολο", t_opts, index=None, placeholder="Διάλεξε ή γράψε", accept_new_options=True, key="al_sym")
kind = b2.selectbox("Συνθήκη", list(db.ALERT_KINDS), format_func=db.ALERT_KINDS.get, key="al_kind",
                    help="Οι τεχνικοί όροι (RSI, μέσοι όροι, υψηλά) ελέγχονται με τις ημερήσιες τιμές. "
                         "RSI κάτω από 30 = «υπερπώληση», πάνω από 70 = «υπεραγορά».")
with st.form("add_alert", clear_on_submit=True):
    c1, c2 = st.columns([1.3, 3])
    if kind in db.NO_VALUE_KINDS:
        val = 1.0
        c1.markdown("&nbsp;")
        c1.caption("Δεν χρειάζεται αριθμός.")
    else:
        dflt = {"rsi_below": 30.0, "rsi_above": 70.0, "move": 3.0}.get(kind, 0.0)
        val = c1.number_input("RSI" if kind.startswith("rsi") else "Τιμή ή %", min_value=0.0,
                              max_value=100.0 if kind.startswith("rsi") else None, value=dflt, step=1.0,
                              format="%.2f" if kind.startswith("rsi") or kind == "move" else "%.4f")
    note = c2.text_input("Σημείωση (προαιρετικά)", placeholder="π.χ. σκέψου αγορά εδώ")
    if st.form_submit_button("🔔 Ορισμός ειδοποίησης", type="primary"):
        if not at or val <= 0:
            st.error("Διάλεξε σύμβολο και βάλε τιμή μεγαλύτερη από 0.")
        else:
            db.add_price_alert(user["id"], at, kind, val, note)
            st.success(f"Ορίστηκε: {at} – {db.ALERT_KINDS[kind]}" + ("" if kind in db.NO_VALUE_KINDS else f" {val:g}"))
als = db.list_price_alerts(user["id"])
if als:
    A = pd.DataFrame([{"id": a["id"], "Σύμβολο": a["ticker"], "Συνθήκη": db.ALERT_KINDS.get(a["kind"], a["kind"]),
                       "Όριο": "—" if a["kind"] in db.NO_VALUE_KINDS else f"{a['value']:g}",
                       "Κατάσταση": "🟢 Ενεργή" if a["active"] else "✅ Στάλθηκε",
                       "Τελευταία φορά": a["triggered_at"].strftime("%d/%m %H:%M") if a["triggered_at"] else "",
                       "Σημείωση": a["note"] or ""} for a in als])
    st.dataframe(A.drop(columns="id"), hide_index=True, width="stretch")
    dl = st.multiselect("Διαγραφή", A["id"], format_func=lambda i: f"#{i} {A.set_index('id').loc[i, 'Σύμβολο']} "
                                                              f"{A.set_index('id').loc[i, 'Συνθήκη']} "
                                                              f"{A.set_index('id').loc[i, 'Όριο']}", key="al_rm", placeholder="Διάλεξε ειδοποιήσεις…")
    if st.button("Διαγραφή ειδοποιήσεων", disabled=not dl):
        for i in dl:
            db.delete_price_alert(user["id"], int(i))
        st.rerun()
else:
    st.caption("Δεν έχεις ειδοποιήσεις τιμής ακόμα.")
