"""Νομικά: στοιχεία παρόχου, όροι χρήσης, πολιτική απορρήτου, μεθοδολογία & κίνδυνοι."""
import streamlit as st

import legal

st.title("⚖️ Νομικά")
if not legal.configured():
    st.warning("Ο διαχειριστής δεν έχει συμπληρώσει ακόμα τα στοιχεία παρόχου (OPERATOR_NAME / ADDRESS / EMAIL).")
t1, t2, t3, t4 = st.tabs(["Μεθοδολογία & κίνδυνοι", "Όροι χρήσης", "Πολιτική απορρήτου", "Στοιχεία παρόχου"])
with t1:
    st.markdown(legal.methodology_md())
with t2:
    st.markdown(legal.terms_md())
with t3:
    st.markdown(legal.privacy_md())
with t4:
    st.markdown(legal.provider_md())
