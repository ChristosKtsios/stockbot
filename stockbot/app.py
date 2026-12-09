"""
Ιστοσελίδα τεχνικής ανάλυσης μετοχών (Streamlit)
Τοπικά:  streamlit run app.py
Online:  Streamlit Community Cloud (βλ. README)
"""
from pathlib import Path

import streamlit as st

import auth
import design
import legal

st.set_page_config(page_title="StockBot · Τεχνική ανάλυση μετοχών", page_icon=str(Path(__file__).parent / "assets" / "logo_icon.svg"), layout="wide")
design.apply()

if auth.handle_links():          # σύνδεσμος «νέος κωδικός» από email
    st.stop()
user = auth.current_user()

if not user:
    st.navigation([st.Page(auth.login_page, title="Σύνδεση", icon=":material/login:")],
                  position="hidden").run()
    st.stop()

# ------------------------------ αποδοχή όρων (έκδοση) ------------------------------
if not legal.accepted(user["id"]):
    def accept_page():
        st.title("Όροι χρήσης & πολιτική απορρήτου")
        st.caption("Πριν συνεχίσεις, διάβασε και αποδέξου τους όρους (ή τη νέα τους έκδοση).")
        with st.expander("Όροι χρήσης", expanded=True):
            st.markdown(legal.terms_md())
        with st.expander("Πολιτική απορρήτου"):
            st.markdown(legal.privacy_md())
        with st.expander("Πηγές δεδομένων"):
            st.markdown(legal.sources_md())
        a1 = st.checkbox("Είμαι 18 ετών ή μεγαλύτερος/η.", key="acc_age")
        a2 = st.checkbox("Διάβασα και αποδέχομαι τους Όρους χρήσης και την Πολιτική απορρήτου.", key="acc_terms")
        a3 = st.checkbox("Κατανοώ ότι η σελίδα δεν δίνει επενδυτικές συμβουλές και ότι στις επενδύσεις μπορώ να χάσω "
                         "χρήματα.", key="acc_risk")
        c1, c2 = st.columns(2)
        if c1.button("Αποδοχή και συνέχεια", type="primary", disabled=not (a1 and a2 and a3), width="stretch"):
            legal.record_acceptance(user["id"])
            st.rerun()
        if c2.button("Αποσύνδεση", width="stretch"):
            auth.logout()
    st.navigation([st.Page(accept_page, title="Όροι", icon=":material/gavel:")], position="hidden").run()
    st.stop()

pages = [
    st.Page("views/analyze.py", title="Αναζήτηση & διάγραμμα", icon=":material/search:", default=True),
    st.Page("views/portfolio.py", title="Αποθηκευμένες αναλύσεις", icon=":material/folder_special:"),
    st.Page("views/account.py", title="Ο λογαριασμός μου", icon=":material/account_circle:"),
    st.Page("views/legal_page.py", title="Νομικά", icon=":material/gavel:"),
]
nav = st.navigation(pages)
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")
with st.sidebar:
    # γρήγορη αναζήτηση από κάθε σελίδα (όπως η μπάρα αναζήτησης των οικονομικών sites)
    with st.form("quick_search", clear_on_submit=True, border=False):
        qs = st.text_input("Αναζήτηση", placeholder="Γρήγορη αναζήτηση: ΔΕΗ, Apple, BTC…",
                           label_visibility="collapsed")
        if st.form_submit_button("Αναζήτηση", icon=":material/search:", width="stretch") and qs.strip():
            st.session_state.open_ticker = qs.strip()
            st.switch_page("views/analyze.py")
    st.divider()
    st.markdown(f"**{user.get('display_name') or user['email'].split('@')[0]}**")
    st.caption(user["email"])
    if st.button("Αποσύνδεση", icon=":material/logout:", width="stretch"):
        auth.logout()
    st.caption("Μόνο ανάλυση: δεν γίνονται συναλλαγές και δεν δίνονται επενδυτικές συμβουλές.")

auth.flash()
nav.run()
