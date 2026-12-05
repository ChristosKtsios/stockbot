"""Ειδήσεις: τίτλοι από ελληνικές και διεθνείς πηγές (με σύνδεσμο στην πηγή)."""
import streamlit as st

import db
import market as M
import news

user = st.session_state.user
st.title("📰 Ειδήσεις")
st.caption("Τίτλοι από δημόσιες ροές RSS – πατάς για να διαβάσεις το άρθρο στην ιστοσελίδα της πηγής. "
           "Η εφαρμογή δεν γράφει και δεν ελέγχει τις ειδήσεις.")


@st.cache_data(ttl=600, show_spinner=False)
def load(group):
    return news.fetch(group)


@st.cache_data(ttl=900, show_spinner=False)
def mine(tickers: tuple):
    out = []
    for t in tickers[:15]:
        for n in M.news(t, 4):
            n["source"] = f"{t} · {n['source']}"
            out.append(n)
    return sorted(out, key=lambda x: x["when"] or 0, reverse=True)


def show(items):
    if not items:
        st.info("Δεν βρέθηκαν ειδήσεις αυτή τη στιγμή.")
    for n in items:
        when = f" · {n['when']:%d/%m %H:%M}" if n.get("when") is not None and n["when"] == n["when"] else ""
        st.markdown(f"**[{n['title']}]({n['url']})**  \n<small>{n['source']}{when}</small>", unsafe_allow_html=True)


my = sorted(set(db.get_watchlist(user["id"])) | {h["ticker"] for h in db.list_holdings(user["id"])})
tabs = st.tabs((["⭐ Οι μετοχές μου"] if my else []) + list(news.FEEDS))
i = 0
if my:
    with tabs[0]:
        show(mine(tuple(my)))
    i = 1
for tab, g in zip(tabs[i:], news.FEEDS):
    with tab:
        show(load(g))
        st.caption("Πηγές: " + ", ".join(n for n, _ in news.FEEDS[g]))
