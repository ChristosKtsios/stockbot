"""
Ιστοσελίδα τεχνικής ανάλυσης μετοχών (Streamlit)
Τοπικά:  streamlit run app.py
Online:  Streamlit Community Cloud (βλ. README)
"""
import streamlit as st

import auth
import legal

st.set_page_config(page_title="Τεχνική Ανάλυση Μετοχών", page_icon="📈", layout="wide")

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
        st.title("📄 Όροι χρήσης & πολιτική απορρήτου")
        st.caption("Πριν συνεχίσεις, διάβασε και αποδέξου τους όρους (ή τη νέα τους έκδοση).")
        with st.expander("Όροι χρήσης", expanded=True):
            st.markdown(legal.terms_md())
        with st.expander("Πολιτική απορρήτου"):
            st.markdown(legal.privacy_md())
        with st.expander("Μεθοδολογία & κίνδυνοι"):
            st.markdown(legal.methodology_md())
        a1 = st.checkbox("Είμαι 18 ετών ή μεγαλύτερος/η.", key="acc_age")
        a2 = st.checkbox("Διάβασα και αποδέχομαι τους Όρους χρήσης και την Πολιτική απορρήτου.", key="acc_terms")
        a3 = st.checkbox("Κατανοώ ότι τα αποτελέσματα είναι εκτιμήσεις μοντέλου και όχι επενδυτική συμβουλή, και ότι "
                         "μπορώ να χάσω χρήματα.", key="acc_risk")
        c1, c2 = st.columns(2)
        if c1.button("Αποδοχή και συνέχεια", type="primary", disabled=not (a1 and a2 and a3), width="stretch"):
            legal.record_acceptance(user["id"])
            st.rerun()
        if c2.button("Αποσύνδεση", width="stretch"):
            auth.logout()
    st.navigation([st.Page(accept_page, title="Όροι", icon=":material/gavel:")], position="hidden").run()
    st.stop()

pages = {
    "Αγορές": [
        st.Page("views/markets.py", title="Αγορές", icon=":material/public:", default=True),
        st.Page("views/analyze.py", title="Ανάλυση", icon=":material/query_stats:"),
        st.Page("views/athex.py", title="Χρηματιστήριο Αθηνών", icon=":material/flag:"),
        st.Page("views/ideas.py", title="Προτάσεις μετοχών", icon=":material/lightbulb:"),
        st.Page("views/screener.py", title="Screener", icon=":material/filter_alt:"),
        st.Page("views/news_page.py", title="Ειδήσεις", icon=":material/newspaper:"),
        st.Page("views/calendars.py", title="Ημερολόγια", icon=":material/calendar_month:"),
    ],
    "Τα δικά μου": [
        st.Page("views/watchlist.py", title="Η λίστα μου", icon=":material/star:"),
        st.Page("views/holdings.py", title="Οι μετοχές μου", icon=":material/account_balance_wallet:"),
        *([] if legal.public_mode() else
          [st.Page("views/model_portfolio.py", title="Προτεινόμενο χαρτοφυλάκιο", icon=":material/pie_chart:")]),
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
        st.Page("views/legal_page.py", title="Νομικά", icon=":material/gavel:"),
        *([st.Page("views/moderation.py", title="Διαχείριση σχολίων", icon=":material/shield:")]
          if user["email"].lower() in {e.strip().lower() for e in legal.cfg("ADMIN_EMAILS", "").split(",") if e.strip()}
          else []),
    ],
}
import mode
SIMPLE_TITLES = ["Αγορές", "Ανάλυση", "Χρηματιστήριο Αθηνών", "Ειδήσεις", "Η λίστα μου", "Οι μετοχές μου",
                 "Αποθηκευμένες αναλύσεις", "Πώς λειτουργεί", "Λογαριασμός & ειδοποιήσεις"]
simple = mode.is_simple()
nav = st.navigation(pages, expanded=True, position="hidden" if simple else "sidebar")
with st.sidebar:
    # γρήγορη αναζήτηση από κάθε σελίδα (όπως η μπάρα αναζήτησης των οικονομικών sites)
    with st.form("quick_search", clear_on_submit=True, border=False):
        qs = st.text_input("🔎 Αναζήτηση", placeholder="Εταιρεία ή σύμβολο, π.χ. ΔΕΗ, Apple, BTC",
                           label_visibility="collapsed")
        if st.form_submit_button("Ανάλυση", icon=":material/search:", width="stretch") and qs.strip():
            st.session_state.open_ticker = qs.strip()
            st.switch_page("views/analyze.py")
    mode.selector()
    if simple:
        # λίγες, βασικές σελίδες· τα υπόλοιπα κάτω από «Περισσότερα»
        allp = [p for sec in pages.values() for p in sec]
        for t in SIMPLE_TITLES:
            pg = next((p for p in allp if p.title == t), None)
            if pg is not None:
                st.page_link(pg, label=pg.title, icon=pg.icon)
        with st.expander("Περισσότερα"):
            for pg in allp:
                if pg.title not in SIMPLE_TITLES:
                    st.page_link(pg, label=pg.title, icon=pg.icon)
    st.divider()
    st.markdown(f"👤 **{user.get('display_name') or user['email']}**")
    st.caption(user["email"])
    if st.button("Αποσύνδεση", icon=":material/logout:", width="stretch"):
        auth.logout()
    st.caption("⚠️ Μόνο ανάλυση – δεν γίνονται συναλλαγές. Αποτελέσματα μοντέλου, όχι επενδυτική συμβουλή. "
               "Δες «Νομικά».")

auth.flash()
nav.run()
