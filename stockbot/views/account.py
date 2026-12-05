import streamlit as st

import auth
import db
import mailer

user = st.session_state.user
st.title("👤 Λογαριασμός")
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
            st.caption("Η αποστολή email δεν έχει ρυθμιστεί ακόμα (βλ. README → Email).")
st.write(f"**Αποθηκευμένες αναλύσεις:** {len(db.list_analyses(user['id']))}")

st.divider()
st.subheader("🔔 Ειδοποιήσεις στο κινητό")
st.markdown("""Θα λαμβάνεις ειδοποίηση όταν αλλάζει η θέση του μοντέλου σε μετοχή που έχεις
ή παρακολουθείς, με εκτίμηση του κόστους συναλλαγής, και προειδοποίηση όταν ανεβαίνει ο κίνδυνος.

**Ο πιο εύκολος τρόπος – εφαρμογή ntfy (δωρεάν, χωρίς λογαριασμό):**
1. Κατέβασε την εφαρμογή **ntfy** (Google Play / App Store).
2. Πάτα **+** και γράψε ένα δικό σου, δύσκολο όνομα «θέματος», π.χ. `metoxes-maria-8k3x`.
3. Γράψε το ίδιο όνομα εδώ και πάτα «Αποθήκευση». Μετά δοκίμασε με το κουμπί «Δοκιμαστική ειδοποίηση».""")
with st.form("notif"):
    topic = st.text_input("Θέμα ntfy", value=db.get_setting(user["id"], "ntfy_topic", "") or "",
                          placeholder="π.χ. metoxes-maria-8k3x", key="ntfy_topic_input",
                          help="Όποιος ξέρει το όνομα μπορεί να δει τις ειδοποιήσεις – διάλεξε κάτι δύσκολο.")
    chat = st.text_input("Telegram chat id (προαιρετικά)", value=db.get_setting(user["id"], "telegram_chat_id", "") or "")
    tvs = {"Συντηρητικό (15%)": "0.15", "Μέτριο (20%)": "0.2", "Επιθετικό (25%)": "0.25"}
    cur = db.get_setting(user["id"], "target_vol", "0.2")
    prof = st.selectbox("Προφίλ ρίσκου για τις ειδοποιήσεις", list(tvs),
                        index=list(tvs.values()).index(cur) if cur in tvs.values() else 1)
    from exchanges import EXCHANGES, label as _lab
    ex_opts = ["Όχι"] + [_lab(e) for e in EXCHANGES]
    cur_ex = db.get_setting(user["id"], "ideas_exchange", None)
    ex_idx = 0 if cur_ex is None else 1 + [e.suffix for e in EXCHANGES].index(cur_ex) if cur_ex in [e.suffix for e in EXCHANGES] else 0
    ideas = st.selectbox("Μηνιαίες προτάσεις μετοχών από", ex_opts, index=ex_idx)
    if st.form_submit_button("Αποθήκευση"):
        if chat and not chat.lstrip("-").isdigit():
            st.error("Το Telegram chat id είναι αριθμός (π.χ. 123456789).")
        elif topic and (len(topic) < 6 or not all(c.isalnum() or c in "-_" for c in topic)):
            st.error("Το θέμα ntfy θέλει τουλάχιστον 6 χαρακτήρες (γράμματα, αριθμούς, - ή _).")
        else:
            db.set_setting(user["id"], "ntfy_topic", topic.strip())
            db.set_setting(user["id"], "telegram_chat_id", chat.strip())
            db.set_setting(user["id"], "target_vol", tvs[prof])
            db.set_setting(user["id"], "ideas_exchange", None if ideas == "Όχι" else EXCHANGES[ex_opts.index(ideas) - 1].suffix)
            st.success("Αποθηκεύτηκε.")
if st.button("Δοκιμαστική ειδοποίηση", icon=":material/notifications:"):
    from notify import send_all
    ok = send_all({"ntfy_topic": db.get_setting(user["id"], "ntfy_topic", "") or "",
                   "telegram_chat_id": db.get_setting(user["id"], "telegram_chat_id", "") or ""},
                  "✅ Δοκιμή", "Οι ειδοποιήσεις της εφαρμογής μετοχών λειτουργούν!")
    st.success("Στάλθηκε μέσω: " + ", ".join(ok)) if ok else st.error(
        "Δεν στάλθηκε. Έλεγξε ότι αποθήκευσες θέμα ntfy (ή Telegram) και ότι ο server έχει πρόσβαση στο διαδίκτυο.")
st.caption("Οι ειδοποιήσεις στέλνονται αυτόματα κάθε εργάσιμη μετά το κλείσιμο Ευρώπης (~18:40) και ΗΠΑ (~23:40) "
           "από το πρόγραμμα alerts.py (βλ. README).")

st.divider()
st.subheader("🏦 Η χρηματιστηριακή μου")
st.caption("Χρησιμοποιείται για να υπολογίζεται το κόστος κάθε συναλλαγής σε όλες τις σελίδες και στις ειδοποιήσεις.")
import fees as Fe
with st.form("broker"):
    names = {b.name: b.key for b in Fe.BROKERS} | {"Δική μου χρηματιστηριακή (ορίζω χρεώσεις)": "custom"}
    curb = db.get_setting(user["id"], "broker", "")
    keys = list(names.values())
    bsel = st.selectbox("Χρηματιστηριακή", list(names), index=keys.index(curb) if curb in keys else 0)
    c1, c2, c3, c4 = st.columns(4)
    gp = lambda k, d: float(db.get_setting(user["id"], k, d) or d)
    pct = c1.number_input("Προμήθεια %", 0.0, 5.0, gp("fee_pct", 0.2), 0.01, format="%.3f")
    mn = c2.number_input("Ελάχιστη (€)", 0.0, 100.0, gp("fee_min", 5.0), 0.5)
    fx = c3.number_input("Μετατροπή νομίσματος %", 0.0, 3.0, gp("fee_fx", 0.5), 0.05)
    fixed = c4.number_input("Σταθερή ανά εντολή (€)", 0.0, 50.0, gp("fee_fixed", 0.0), 0.5)
    st.caption("Τα πεδία χρεώσεων ισχύουν μόνο για «Δική μου χρηματιστηριακή». Βρες τα στον τιμοκατάλογο της εταιρείας σου.")
    if st.form_submit_button("Αποθήκευση"):
        db.set_setting(user["id"], "broker", names[bsel])
        for k, v in (("fee_pct", pct), ("fee_min", mn), ("fee_fx", fx), ("fee_fixed", fixed)):
            db.set_setting(user["id"], k, v)
        st.success("Αποθηκεύτηκε.")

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
st.subheader("📦 Τα δεδομένα σου")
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
