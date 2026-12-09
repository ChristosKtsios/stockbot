"""
Σύνδεση χρηστών.
- Αν στα Secrets υπάρχει ενότητα [auth] → σύνδεση με Google (st.login).
- Αλλιώς → λογαριασμοί με email και κωδικό, αποθηκευμένοι με ασφαλές hashing.
"""
import re
import time

import streamlit as st

import db
import legal
import mailer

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


# ------------------------------ σύνδεσμοι από email ------------------------------
def handle_links() -> bool:
    """Αν η διεύθυνση έχει ?reset=… ή ?verify=…, δείχνει την αντίστοιχη οθόνη. True αν χειρίστηκε κάτι
    (τότε η κλήση πρέπει να σταματήσει εκεί)."""
    qp = st.query_params
    if "verify" in qp:
        uid = db.use_token(qp.get("verify", ""), "verify")
        st.query_params.clear()
        if uid:
            db.mark_verified(uid)
            st.session_state["_flash"] = ("success", "✅ Το email σου επιβεβαιώθηκε. Ευχαριστούμε!")
        else:
            st.session_state["_flash"] = ("error", "Ο σύνδεσμος επιβεβαίωσης δεν ισχύει (έληξε ή χρησιμοποιήθηκε). "
                                                   "Ζήτησε νέο από τη σελίδα «Λογαριασμός».")
        return False
    if "reset" in qp:
        def reset_page():
            raw = st.query_params.get("reset", "")
            st.title("Νέος κωδικός")
            uid = db.use_token(raw, "reset", consume=False)
            if not uid:
                st.error("Ο σύνδεσμος επαναφοράς δεν ισχύει: έληξε (30 λεπτά), χρησιμοποιήθηκε ήδη ή είναι λάθος.")
                if st.button("Επιστροφή στη σύνδεση", type="primary"):
                    st.query_params.clear()
                    st.rerun()
                return
            with st.form("reset_pw"):
                p1 = st.text_input("Νέος κωδικός (τουλάχιστον 8 χαρακτήρες)", type="password")
                p2 = st.text_input("Επανάληψη νέου κωδικού", type="password")
                go = st.form_submit_button("Αποθήκευση νέου κωδικού", type="primary", width="stretch")
            if go:
                if len(p1) < 8:
                    st.error("Ο κωδικός πρέπει να έχει τουλάχιστον 8 χαρακτήρες.")
                elif p1 != p2:
                    st.error("Οι κωδικοί δεν ταιριάζουν.")
                elif db.use_token(raw, "reset") == uid:          # τώρα «καίγεται» (μία χρήση)
                    db.change_password(uid, p1)
                    db.mark_verified(uid)                       # άνοιξε σύνδεσμο από το email του → το κατέχει
                    u = db.get_user(uid)
                    mailer.send_changed(u["email"])
                    st.session_state.pop("user", None)
                    st.query_params.clear()
                    st.session_state["_flash"] = ("success", "Ο κωδικός άλλαξε. Συνδέσου με τον νέο κωδικό.")
                    st.rerun()
                else:
                    st.error("Ο σύνδεσμος μόλις έληξε. Ζήτησε νέο.")
        st.navigation([st.Page(reset_page, title="Νέος κωδικός", icon=":material/key:")], position="hidden").run()
        return True
    return False


def flash() -> None:
    f = st.session_state.pop("_flash", None)
    if f:
        getattr(st, f[0])(f[1])


def send_verification(user_id: int, email: str) -> str:
    """Στέλνει email επιβεβαίωσης. Επιστρέφει μήνυμα για τον χρήστη."""
    if not mailer.configured():
        return "Η αποστολή email δεν έχει ρυθμιστεί ακόμα από τον διαχειριστή."
    tok = db.create_token(user_id, "verify")
    if tok is None:
        return "Στάλθηκαν ήδη αρκετά email την τελευταία ώρα. Δοκίμασε αργότερα."
    return ("📧 Σου στείλαμε email επιβεβαίωσης. Δες και τα Ανεπιθύμητα (spam)." if mailer.send_verify(email, tok)
            else "Δεν ήταν δυνατή η αποστολή του email τώρα. Δοκίμασε αργότερα.")


def login_page() -> None:
    import design
    st.html("<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl']{display:none!important}"
            "@media (max-width:640px){.st-key-login_wrap [data-testid='stHorizontalBlock']"
            "{flex-direction:column-reverse}}</style>")     # στο κινητό η φόρμα πρώτη
    with st.container(key="login_wrap"):
        left, _, right = st.columns([1.15, 0.12, 1], vertical_alignment="center")
        with left:
            design.login_intro()
        with right:
            _login_forms()
            st.caption("Μόνο ανάλυση: δεν γίνονται αγορές ή πωλήσεις και δεν δίνονται επενδυτικές συμβουλές.")


def _login_forms() -> None:
    if google_enabled():
        if st.button("Σύνδεση με Google", type="primary", icon=":material/login:", width="stretch"):
            providers = [k for k in st.secrets["auth"] if isinstance(st.secrets["auth"][k], dict)]
            st.login(providers[0]) if providers else st.login()
        return

    flash()
    tab_in, tab_up, tab_fg = st.tabs(["Σύνδεση", "Εγγραφή", "Ξέχασα κωδικό"])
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
            ag = st.checkbox("Είμαι 18 ετών ή μεγαλύτερος/η.", key="su_age")
            tm = st.checkbox("Αποδέχομαι τους Όρους χρήσης και την Πολιτική απορρήτου (δες παρακάτω) και κατανοώ "
                             "ότι τα αποτελέσματα δεν είναι επενδυτική συμβουλή.", key="su_terms")
            ok2 = st.form_submit_button("Δημιουργία λογαριασμού", type="primary", width="stretch")
        if ok2:
            if not EMAIL_RE.match(email2.strip()):
                st.error("Μη έγκυρο email.")
            elif len(pw1) < 8:
                st.error("Ο κωδικός πρέπει να έχει τουλάχιστον 8 χαρακτήρες.")
            elif pw1 != pw2:
                st.error("Οι κωδικοί δεν ταιριάζουν.")
            elif not (ag and tm):
                st.error("Για να συνεχίσεις πρέπει να είσαι 18+ και να αποδεχτείς τους όρους.")
            elif db.local_user_exists(email2):
                st.error("Υπάρχει ήδη λογαριασμός με αυτό το email.")
            else:
                uid = db.create_local_user(email2, pw1, name)
                legal.record_acceptance(uid)
                if mailer.configured():
                    st.session_state["_flash"] = ("info", send_verification(uid, email2.strip().lower()))
                st.session_state.user = db.check_local_user(email2, pw1)
                st.rerun()
        with st.expander("Όροι χρήσης"):
            st.markdown(legal.terms_md())
        with st.expander("Πολιτική απορρήτου"):
            st.markdown(legal.privacy_md())

    with tab_fg:
        if not mailer.configured():
            st.warning("Η αποστολή email δεν έχει ρυθμιστεί ακόμα. Επικοινώνησε με τον διαχειριστή της σελίδας "
                       f"({legal.operator()['email']}) για επαναφορά κωδικού.")
        st.caption("Γράψε το email του λογαριασμού σου. Θα λάβεις σύνδεσμο (ισχύει 30 λεπτά) για να ορίσεις νέο κωδικό.")
        with st.form("forgot"):
            fe = st.text_input("Email", key="fg_email")
            go = st.form_submit_button("Αποστολή συνδέσμου", type="primary", width="stretch",
                                       disabled=not mailer.configured())
        if go:
            if not EMAIL_RE.match(fe.strip()):
                st.error("Μη έγκυρο email.")
            else:
                uid = db.local_user_id(fe)
                if uid:
                    tok = db.create_token(uid, "reset")
                    if tok:
                        mailer.send_reset(fe.strip().lower(), tok)
                # ίδιο μήνυμα πάντα: δεν αποκαλύπτουμε αν υπάρχει λογαριασμός με αυτό το email
                st.success("Αν υπάρχει λογαριασμός με αυτό το email, σου στείλαμε σύνδεσμο επαναφοράς. "
                           "Δες και τα Ανεπιθύμητα (spam).")
