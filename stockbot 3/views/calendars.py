"""Ημερολόγια: επόμενα αποτελέσματα και μερίσματα."""
import pandas as pd
import streamlit as st

import uistate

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
uistate.bind("calendars", {"cal_src": (opts[0], None), "cal_days": ("30 ημέρες", ["7 ημέρες", "30 ημέρες", "90 ημέρες"])})
uistate.ensure("cal_src", opts, opts[0])
src = st.selectbox("Μετοχές", opts, key="cal_src")
tickers = mine if src.startswith("⭐") else UNIVERSES[src]["tickers"]
tickers = tuple(t for t in tickers if "-" not in t or "." in t)[:60]          # χωρίς κρύπτο
days = st.segmented_control("Επόμενες", ["7 ημέρες", "30 ημέρες", "90 ημέρες"], key="cal_days") or "30 ημέρες"
horizon = pd.Timestamp.today().normalize() + pd.Timedelta(days=int(days.split()[0]))
today = pd.Timestamp.today().normalize()

with st.spinner(f"Φόρτωση ημερολογίου για {len(tickers)} μετοχές…"):
    D = info(tickers)

tab_e, tab_d, tab_m = st.tabs(["📊 Αποτελέσματα", "💶 Μερίσματα", "🏦 Οικονομικό (ΕΚΤ / Fed)"])
with tab_m:
    import macro_calendar as MC
    ev = MC.upcoming(int(days.split()[0]) if days != "7 ημέρες" else 7)
    if not ev:
        st.info("Καμία απόφαση κεντρικής τράπεζας σε αυτό το διάστημα.")
    else:
        st.dataframe(pd.DataFrame([{"Ημερομηνία": e[0], "Τράπεζα": e[1], "Γεγονός": e[2], "Ώρα": e[3],
                                    "Σε ημέρες": (pd.Timestamp(e[0]) - today).days, "Πηγή": e[4]} for e in ev]),
                     hide_index=True, width="stretch",
                     column_config={"Ημερομηνία": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                    "Πηγή": st.column_config.LinkColumn(display_text="επίσημο ημερολόγιο")})
    st.caption(f"Οι αποφάσεις επιτοκίων κινούν συχνά όλη την αγορά. Επίσημα χρονοδιαγράμματα ΕΚΤ και Fed "
               f"(έλεγχος {MC.CHECKED}). Στοιχεία όπως πληθωρισμός και ανεργία δεν περιλαμβάνονται ακόμα.")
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

uistate.persist("calendars")
