"""Διαχείριση κοινότητας (μόνο για διαχειριστές – ADMIN_EMAILS)."""
import streamlit as st

import db
import legal

user = st.session_state.user
admins = {e.strip().lower() for e in legal.cfg("ADMIN_EMAILS", "").split(",") if e.strip()}
if user["email"].lower() not in admins:
    st.error("Μόνο για διαχειριστές.")
    st.stop()
st.title("🛡️ Διαχείριση σχολίων")
st.caption("Σχόλια με αναφορές. Μετά από 3 αναφορές κρύβονται αυτόματα μέχρι να αποφασίσεις. "
           "Κράτα σύντομη αιτιολόγηση για κάθε αφαίρεση (Κανονισμός (ΕΕ) 2022/2065 – DSA).")
rows = db.reported_comments()
if not rows:
    st.success("Καμία αναφορά.")
for r in rows:
    with st.container(border=True):
        st.markdown(f"**{r['ticker']}** · {r['author']} · {r['created_at']:%d/%m/%Y %H:%M} · "
                    f"🚩 {r['reports']} · {'κρυμμένο' if r['hidden'] else 'ορατό'}")
        st.text(r["body"])
        c1, c2, c3 = st.columns(3)
        if c1.button("Διαγραφή", key=f"md_{r['id']}"):
            db.moderate_comment(r["id"], "delete")
            st.rerun()
        if c2.button("Απόκρυψη", key=f"mh_{r['id']}"):
            db.moderate_comment(r["id"], "hide")
            st.rerun()
        if c3.button("Επαναφορά (εντάξει)", key=f"mr_{r['id']}"):
            db.moderate_comment(r["id"], "restore")
            st.rerun()
