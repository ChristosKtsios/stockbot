"""Ημερολόγια: επόμενα αποτελέσματα και μερίσματα."""
import pandas as pd
import streamlit as st

import db
import market as M
from universes import UNIVERSES

user = st.session_state.user
st.title("📅 Ημερολόγια")
st.caption("Πότε ανακοινώνουν αποτελέσματα και πότε κόβουν μέρισμα οι μετοχές που σε ενδιαφέρουν. "
           "Γύρω από τα αποτελέσματα οι τιμές κινούνται συχνά απότομα. Στοιχεία από Yahoo Finance.")


@st.cache_data(ttl=12 * 3600, show_spinner=False)
def info(tickers: tuple):
    return pd.DataFrame([M.calendar_info(t) for t in tickers])


mine = sorted(set(db.get_watchlist(user["id"])) | {h["ticker"] for h in db.list_holdings(user["id"])})
opts = (["⭐ Η λίστα μου & οι μετοχές μου"] if mine else []) + list(UNIVERSES)
src = st.selectbox("Μετοχές", opts)
tickers = mine if src.startswith("⭐") else UNIVERSES[src]["tickers"]
tickers = tuple(t for t in tickers if "-" not in t or "." in t)[:60]          # χωρίς κρύπτο
days = st.segmented_control("Επόμενες", ["7 ημέρες", "30 ημέρες", "90 ημέρες"], default="30 ημέρες") or "30 ημέρες"
horizon = pd.Timestamp.today().normalize() + pd.Timedelta(days=int(days.split()[0]))
today = pd.Timestamp.today().normalize()

with st.spinner(f"Φόρτωση ημερολογίου για {len(tickers)} μετοχές…"):
    D = info(tickers)

tab_e, tab_d = st.tabs(["📊 Αποτελέσματα", "💶 Μερίσματα"])
with tab_e:
    if "Αποτελέσματα" in D:
        E = D.dropna(subset=["Αποτελέσματα"])
        E = E[(E["Αποτελέσματα"] >= today) & (E["Αποτελέσματα"] <= horizon)].sort_values("Αποτελέσματα")
    else:
        E = pd.DataFrame()
    if E.empty:
        st.info("Καμία ανακοίνωση αποτελεσμάτων σε αυτό το διάστημα.")
    else:
        E = E.assign(**{"Σε ημέρες": (E["Αποτελέσματα"] - today).dt.days})
        cols = [c for c in ["Σύμβολο", "Αποτελέσματα", "Σε ημέρες", "Εκτίμηση EPS"] if c in E]
        st.dataframe(E[cols], hide_index=True, width="stretch",
                     column_config={"Αποτελέσματα": st.column_config.DateColumn(format="DD/MM/YYYY")})
with tab_d:
    if "Αποκοπή μερίσματος" in D:
        V = D.dropna(subset=["Αποκοπή μερίσματος"])
        V = V[(V["Αποκοπή μερίσματος"] >= today) & (V["Αποκοπή μερίσματος"] <= horizon)].sort_values("Αποκοπή μερίσματος")
    else:
        V = pd.DataFrame()
    if V.empty:
        st.info("Καμία αποκοπή μερίσματος σε αυτό το διάστημα.")
    else:
        cols = [c for c in ["Σύμβολο", "Αποκοπή μερίσματος", "Τελευταίο μέρισμα", "Μερισματική απόδοση"] if c in V]
        st.dataframe(V[cols], hide_index=True, width="stretch",
                     column_config={"Αποκοπή μερίσματος": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                    "Μερισματική απόδοση": st.column_config.NumberColumn(format="percent")})
    st.caption("Για να πάρεις το μέρισμα πρέπει να έχεις τη μετοχή **πριν** την ημέρα αποκοπής. Την ημέρα αποκοπής "
               "η τιμή πέφτει περίπου όσο το μέρισμα, άρα δεν είναι «δωρεάν χρήματα».")
st.caption("Το οικονομικό ημερολόγιο (επιτόκια, πληθωρισμός κ.λπ.) δεν περιλαμβάνεται: δεν υπάρχει αξιόπιστη δωρεάν πηγή.")
