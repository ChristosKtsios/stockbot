import streamlit as st

import auth
import db
import mailer

user = st.session_state.user
st.title("Ο λογαριασμός μου")
st.write(f"**Όνομα:** {user.get('display_name') or '–'}")
st.write(f"**Email:** {user['email']}")
st.write(f"**Τρόπος σύνδεσης:** {'Google' if user['user_key'].startswith('google:') else 'Email και κωδικός'}")
if user["user_key"].startswith("local:"):
    if db.is_verified(user["id"]):
        st.write("**Επιβεβαίωση email:** ✅ επιβεβαιωμένο")
    else:
        c1, c2 = st.columns([3, 2])
        c1.write("**Επιβεβαίωση email:** ⏳ δεν έχει επιβεβαιωθεί (χρειάζεται για να λάβεις email επαναφοράς "
                 "με σιγουριά ότι είναι δικό σου)")
        if c2.button("Αποστολή email επιβεβαίωσης", disabled=not mailer.configured()):
            st.info(auth.send_verification(user["id"], user["email"]))
        if not mailer.configured():
            st.caption("Η αποστολή email δεν είναι διαθέσιμη αυτή τη στιγμή. Δοκίμασε ξανά αργότερα.")
st.write(f"**Αποθηκευμένες αναλύσεις:** {len(db.list_analyses(user['id']))}")

if user["user_key"].startswith("local:"):
    st.divider()
    st.subheader("Αλλαγή κωδικού")
    with st.form("pw", clear_on_submit=True):
        old = st.text_input("Τρέχων κωδικός", type="password")
        new1 = st.text_input("Νέος κωδικός (τουλάχιστον 8 χαρακτήρες)", type="password")
        new2 = st.text_input("Επανάληψη νέου κωδικού", type="password")
        ok = st.form_submit_button("Αλλαγή")
    if ok:
        if not db.check_local_user(user["email"], old):
            st.error("Λάθος τρέχων κωδικός.")
        elif len(new1) < 8 or new1 != new2:
            st.error("Ο νέος κωδικός πρέπει να έχει ≥ 8 χαρακτήρες και να ταιριάζει με την επανάληψη.")
        else:
            db.change_password(user["id"], new1)
            mailer.send_changed(user["email"])        # ειδοποίηση ασφαλείας (αν έχει ρυθμιστεί email)
            st.success("Ο κωδικός άλλαξε.")

st.divider()
st.subheader("Τα δεδομένα σου")
import json  # noqa: E402

acc = (db.get_setting(user["id"], "terms_accepted", "") or "").split("|")
if len(acc) >= 2:
    st.caption(f"Αποδέχτηκες τους όρους (έκδοση {acc[0]}) στις {acc[1][:16].replace('T', ' ')}. "
               "Κείμενα: σελίδα «Νομικά».")
st.download_button("⬇️ Λήψη όλων των δεδομένων μου (JSON)",
                   json.dumps(db.export_user_data(user["id"]), ensure_ascii=False, indent=1, default=str).encode("utf-8"),
                   file_name="ta-dedomena-mou.json", mime="application/json",
                   help="Δικαίωμα πρόσβασης και φορητότητας (GDPR άρθρα 15 & 20).")
st.divider()
st.subheader("Διαγραφή λογαριασμού")
with st.popover("Διαγραφή λογαριασμού και όλων των αναλύσεων", icon=":material/warning:"):
    st.write("Θα διαγραφούν οριστικά ο λογαριασμός σου και όλες οι αποθηκευμένες αναλύσεις.")
    confirm = st.text_input("Γράψε ΔΙΑΓΡΑΦΗ για επιβεβαίωση")
    if st.button("Οριστική διαγραφή", type="primary", disabled=confirm != "ΔΙΑΓΡΑΦΗ"):
        db.delete_user(user["id"])
        auth.logout()
