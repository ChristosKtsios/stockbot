"""
Ιστοσελίδα τεχνικής ανάλυσης μετοχών (Streamlit)
Τοπικά:  streamlit run app.py
Online:  Streamlit Community Cloud (βλ. README)
"""
import streamlit as st

import auth

st.set_page_config(page_title="Τεχνική Ανάλυση Μετοχών", page_icon="📈", layout="wide")

user = auth.current_user()

if not user:
    st.navigation([st.Page(auth.login_page, title="Σύνδεση", icon=":material/login:")],
                  position="hidden").run()
    st.stop()

pages = {
    "Αγορές": [
        st.Page("views/markets.py", title="Αγορές", icon=":material/public:", default=True),
        st.Page("views/analyze.py", title="Ανάλυση", icon=":material/query_stats:"),
        st.Page("views/ideas.py", title="Προτάσεις μετοχών", icon=":material/lightbulb:"),
        st.Page("views/calendars.py", title="Ημερολόγια", icon=":material/calendar_month:"),
    ],
    "Τα δικά μου": [
        st.Page("views/watchlist.py", title="Η λίστα μου", icon=":material/star:"),
        st.Page("views/holdings.py", title="Οι μετοχές μου", icon=":material/account_balance_wallet:"),
        st.Page("views/model_portfolio.py", title="Προτεινόμενο χαρτοφυλάκιο", icon=":material/pie_chart:"),
        st.Page("views/portfolio.py", title="Αποθηκευμένες αναλύσεις", icon=":material/folder_special:"),
    ],
    "Εργαλεία": [
        st.Page("views/tools.py", title="Εργαλεία & υπολογιστές", icon=":material/calculate:"),
        st.Page("views/fees_page.py", title="Πλατφόρμες & προμήθειες", icon=":material/payments:"),
        st.Page("views/accuracy.py", title="Ακρίβεια προγνώσεων", icon=":material/target:"),
    ],
    "Βοήθεια": [
        st.Page("views/guide.py", title="Πώς λειτουργεί", icon=":material/menu_book:"),
        st.Page("views/account.py", title="Λογαριασμός & ειδοποιήσεις", icon=":material/account_circle:"),
    ],
}
nav = st.navigation(pages, expanded=True)
with st.sidebar:
    # γρήγορη αναζήτηση από κάθε σελίδα (όπως η μπάρα αναζήτησης των οικονομικών sites)
    with st.form("quick_search", clear_on_submit=True, border=False):
        qs = st.text_input("🔎 Αναζήτηση", placeholder="Εταιρεία ή σύμβολο, π.χ. Apple, BTC",
                           label_visibility="collapsed")
        if st.form_submit_button("Ανάλυση", icon=":material/search:", width="stretch") and qs.strip():
            st.session_state.open_ticker = qs.strip()
            st.switch_page("views/analyze.py")
    st.divider()
    st.markdown(f"👤 **{user.get('display_name') or user['email']}**")
    st.caption(user["email"])
    if st.button("Αποσύνδεση", icon=":material/logout:", width="stretch"):
        auth.logout()
    st.caption("⚠️ Μόνο ανάλυση – δεν γίνονται συναλλαγές. Όχι επενδυτική συμβουλή.")

nav.run()
