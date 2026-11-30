from datetime import timezone
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.io as pio
import streamlit as st

import analysis as A
import db
import forecast as F
from plotting import figure_html

user = st.session_state.user
try:
    TZ = ZoneInfo(st.context.timezone or "Europe/Athens")
except Exception:
    TZ = ZoneInfo("Europe/Athens")


@st.cache_data(ttl=900, show_spinner=False)
def current(ticker):
    df, name = A.get_data(ticker, "5y")
    fc = F.forecast(df)
    return float(df["Close"].iloc[-1]), fc["exposure"], fc["action"], fc["date"], fc["drop_risk"]


def local(dt):
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ).strftime("%d/%m/%Y %H:%M")


st.title("📁 Αποθηκευμένες αναλύσεις")
st.caption("Οι αναλύσεις και τα διαγράμματα που έχεις αποθηκεύσει. Τα βλέπεις μόνο εσύ.")

tab_saved, tab_watch = st.tabs(["Αποθηκευμένες αναλύσεις", "Λίστα παρακολούθησης"])

# ============================ αποθηκευμένες ============================
with tab_saved:
    items = db.list_analyses(user["id"])
    if not items:
        st.info("Δεν έχεις αποθηκεύσει ακόμα καμία ανάλυση.")
        st.page_link("views/analyze.py", label="Κάνε την πρώτη σου ανάλυση", icon=":material/query_stats:")
    else:
        tickers = sorted({i["ticker"] for i in items})
        c1, c2 = st.columns([3, 1])
        chosen = c1.multiselect("Φίλτρο μετοχής", tickers, placeholder="Όλες οι μετοχές")
        c2.metric("Αποθηκευμένες", len(items))
        if chosen:
            items = [i for i in items if i["ticker"] in chosen]

        summary = pd.DataFrame([{"Μετοχή": i["ticker"], "Εταιρεία": i["name"],
                                 "Αποθήκευση": local(i["created_at"]), "Τιμή τότε": i["price"],
                                 "Απόφαση τότε": i["decision"]} for i in items])
        st.dataframe(summary, hide_index=True, width="stretch",
                     column_config={"Τιμή τότε": st.column_config.NumberColumn(format="%.2f")})

        for i in items:
            aid = i["id"]
            title = f"**{i['ticker']}** · {i['name']} · {local(i['created_at'])} · {i['decision']}"
            with st.expander(title):
                fcs = (i["backtest"] or {}).get("forecast")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Τιμή τότε", f"{i['price']:,.2f}")
                if fcs:
                    m2.metric("Θέση τότε", f"{fcs['exposure']:.0%}")
                    m3.metric("Κίνδυνος πτώσης τότε", F.risk_text(fcs['drop_risk']))
                    st.caption(f"Εύρος 68% τότε: {fcs['range68'][0]:,.2f} – {fcs['range68'][1]:,.2f} · "
                               f"εύρος 95%: {fcs['range95'][0]:,.2f} – {fcs['range95'][1]:,.2f}")
                else:
                    m2.metric("Σκορ τότε", f"{i['score']:+d}")
                    m3.metric("Απόφαση τότε", i["decision"])
                m4.metric("Δεδομένα έως", i["data_date"])
                st.caption(f"{i['exchange']} · ιστορικό {i['period']}")

                # ---- σύγκριση με σήμερα ----
                if st.toggle("Σύγκριση με σήμερα", key=f"cmp{aid}"):
                    try:
                        with st.spinner("Φόρτωση τρέχουσας τιμής…"):
                            px, expo, act, dd, risk = current(i["ticker"])
                        n1, n2, n3 = st.columns(3)
                        n1.metric(f"Τιμή σήμερα ({dd})", f"{px:,.2f}", f"{px / i['price'] - 1:+.2%} από την αποθήκευση")
                        n2.metric("Θέση σήμερα", f"{expo:.0%}", act, delta_color="off", delta_arrow="off")
                        n3.metric("Κίνδυνος πτώσης σήμερα", f"{risk:.0%}")
                        if fcs:
                            lo, hi = fcs["range68"]
                            lo2, hi2 = fcs["range95"]
                            where = ("μέσα στο εύρος 68%" if lo <= px <= hi else
                                     "μέσα στο εύρος 95%" if lo2 <= px <= hi2 else "έξω από το εύρος 95%")
                            st.info(f"Η σημερινή τιμή είναι **{where}** της πρόγνωσης που είχες αποθηκεύσει.")
                    except Exception as e:
                        st.error(str(e))

                # ---- διάγραμμα ----
                if st.toggle("Εμφάνιση διαγράμματος", key=f"fig{aid}"):
                    fj = db.get_figure(user["id"], aid)
                    if fj:
                        st.plotly_chart(pio.from_json(fj), width="stretch", key=f"pl{aid}")
                        st.download_button("Λήψη διαγράμματος (HTML)", figure_html(fj),
                                           file_name=f"{i['ticker']}_{i['data_date']}.html",
                                           mime="text/html", icon=":material/download:", key=f"dl{aid}")

                # ---- θεωρίες ----
                if st.toggle("Τι έλεγε κάθε θεωρία", key=f"th{aid}"):
                    for v in i["verdicts"]:
                        icon = {2: "🟩🟩", 1: "🟩", 0: "⬜", -1: "🟥", -2: "🟥🟥"}[max(-2, min(2, v["score"]))]
                        st.markdown(f"{icon} **{v['theory']}** `{v['score']:+d}` – {v['text']}")
                    bt = i["backtest"]
                    if bt and "strategy" in bt:
                        st.caption(f"Backtest τότε: στρατηγική {bt['strategy']:+.1%} vs κράτηση "
                                   f"{bt['buy_hold']:+.1%} · μέγ. πτώση {bt['max_dd']:.1%}")

                # ---- σημείωση / διαγραφή ----
                note = st.text_area("Σημείωση", value=i["note"] or "", key=f"note{aid}")
                b1, b2, b3 = st.columns(3)
                if b1.button("Αποθήκευση σημείωσης", key=f"sn{aid}", width="stretch"):
                    db.update_note(user["id"], aid, note)
                    st.toast("Η σημείωση αποθηκεύτηκε")
                if b2.button("Νέα ανάλυση τώρα", key=f"re{aid}", width="stretch"):
                    st.session_state.open_ticker = i["ticker"]
                    st.switch_page("views/analyze.py")
                with b3.popover("Διαγραφή", icon=":material/delete:", width="stretch"):
                    st.write("Σίγουρα; Δεν αναιρείται.")
                    if st.button("Ναι, διαγραφή", key=f"del{aid}", type="primary"):
                        db.delete_analysis(user["id"], aid)
                        st.rerun()

# ============================ λίστα παρακολούθησης ============================
with tab_watch:
    wl = db.get_watchlist(user["id"])
    if not wl:
        st.info("Η λίστα είναι κενή. Πρόσθεσε μετοχές από τη σελίδα «Ανάλυση».")
    else:
        if st.button("Έλεγχος σημάτων τώρα", type="primary", icon=":material/refresh:"):
            rows = []
            prog = st.progress(0.0)
            for k, t in enumerate(wl, 1):
                try:
                    px, expo, act, dd, risk = current(t)
                    rows.append({"Μετοχή": t, "Τιμή": px, "Θέση": f"{expo:.0%}", "Ενέργεια": act,
                                 "Κίνδυνος πτώσης": f"{risk:.0%}", "Ημερομηνία": dd})
                except Exception as e:
                    rows.append({"Μετοχή": t, "Απόφαση": f"σφάλμα: {e}"})
                prog.progress(k / len(wl))
            prog.empty()
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        for t in wl:
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f"**{t}**")
            if c2.button("Ανάλυση", key=f"wa{t}", width="stretch"):
                st.session_state.open_ticker = t
                st.switch_page("views/analyze.py")
            if c3.button("Αφαίρεση", key=f"wr{t}", width="stretch"):
                db.remove_watch(user["id"], t)
                st.rerun()
