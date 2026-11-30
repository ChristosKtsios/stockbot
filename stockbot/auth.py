"""
Σύνδεση χρηστών.
- Αν στα Secrets υπάρχει ενότητα [auth] → σύνδεση με Google (st.login).
- Αλλιώς → λογαριασμοί με email και κωδικό, αποθηκευμένοι με ασφαλές hashing.
"""
import re
import time

import streamlit as st

import db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def google_enabled() -> bool:
    try:
        return "auth" in st.secrets
    except Exception:
        return False


def current_user() -> dict | None:
    if google_enabled():
        try:
            if st.user.is_logged_in:
                if "user" not in st.session_state:
                    st.session_state.user = db.get_or_create_oauth_user(
                        "google", st.user.email, st.user.get("name", ""))
                return st.session_state.user
        except Exception:
            pass
    return st.session_state.get("user")


def logout() -> None:
    st.session_state.pop("user", None)
    if google_enabled():
        st.logout()
    st.rerun()


def _throttled() -> bool:
    fails = st.session_state.get("login_fails", [])
    fails = [t for t in fails if time.time() - t < 60]
    st.session_state.login_fails = fails
    return len(fails) >= 5


def login_page() -> None:
    st.title("📈 Τεχνική Ανάλυση Μετοχών")
    st.caption("Ανάλυση με 8 καθιερωμένες θεωρίες σε χρηματιστήρια όλου του κόσμου. "
               "Αποθήκευσε τις αναλύσεις σου στο προσωπικό σου χαρτοφυλάκιο.")
    st.info("Η σελίδα κάνει **μόνο ανάλυση**. Δεν γίνονται αγορές ή πωλήσεις μετοχών.", icon="ℹ️")

    if google_enabled():
        if st.button("Σύνδεση με Google", type="primary", icon=":material/login:", width="stretch"):
            providers = [k for k in st.secrets["auth"] if isinstance(st.secrets["auth"][k], dict)]
            st.login(providers[0]) if providers else st.login()
        return

    tab_in, tab_up = st.tabs(["Σύνδεση", "Νέος λογαριασμός"])
    with tab_in:
        with st.form("login"):
            email = st.text_input("Email")
            pw = st.text_input("Κωδικός", type="password")
            ok = st.form_submit_button("Σύνδεση", type="primary", width="stretch")
        if ok:
            if _throttled():
                st.error("Πολλές αποτυχημένες προσπάθειες. Δοκίμασε ξανά σε ένα λεπτό.")
            elif (u := db.check_local_user(email, pw)):
                st.session_state.user = u
                st.session_state.pop("login_fails", None)
                st.rerun()
            else:
                st.session_state.login_fails.append(time.time())
                st.error("Λάθος email ή κωδικός.")

    with tab_up:
        with st.form("signup"):
            name = st.text_input("Όνομα (προαιρετικά)")
            email2 = st.text_input("Email", key="su_email")
            pw1 = st.text_input("Κωδικός (τουλάχιστον 8 χαρακτήρες)", type="password", key="su_pw1")
            pw2 = st.text_input("Επανάληψη κωδικού", type="password", key="su_pw2")
            ok2 = st.form_submit_button("Δημιουργία λογαριασμού", type="primary", width="stretch")
        if ok2:
            if not EMAIL_RE.match(email2.strip()):
                st.error("Μη έγκυρο email.")
            elif len(pw1) < 8:
                st.error("Ο κωδικός πρέπει να έχει τουλάχιστον 8 χαρακτήρες.")
            elif pw1 != pw2:
                st.error("Οι κωδικοί δεν ταιριάζουν.")
            elif db.local_user_exists(email2):
                st.error("Υπάρχει ήδη λογαριασμός με αυτό το email.")
            else:
                db.create_local_user(email2, pw1, name)
                st.session_state.user = db.check_local_user(email2, pw1)
                st.rerun()
