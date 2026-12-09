"""
Αυτόματη αποθήκευση επιλογών οθόνης ανά χρήστη (φίλτρα, δείκτες, διάστημα…).
Χρήση σε μια σελίδα:
    uistate.bind("analyze", {"iv": ("Ημέρα", list_of_options), "log": (False, None)})
    ... widgets με key="iv" κ.λπ. ΧΩΡΙΣ default/index (τα βάζει το bind) ...
    uistate.persist("analyze")
"""
import streamlit as st

import db


def _uid():
    u = st.session_state.get("user")
    return u["id"] if u else None


def _ok(v, opts):
    if opts is None:
        return True
    if isinstance(v, list):
        return all(x in opts for x in v)
    return v in opts


def _saved(page: str) -> dict:
    """Οι αποθηκευμένες τιμές (φορτώνονται μία φορά ανά συνεδρία και μένουν στη μνήμη)."""
    k = f"_ui_saved_{page}"
    if k not in st.session_state:
        uid = _uid()
        st.session_state[k] = dict(db.get_ui(uid, page)) if uid else {}
    return st.session_state[k]


def bind(page: str, spec: dict) -> None:
    """spec: key -> (προεπιλογή, επιτρεπτές τιμές ή None). Γεμίζει το session_state από τα αποθηκευμένα.
    Μπορεί να κληθεί πολλές φορές στην ίδια σελίδα (τα κλειδιά προστίθενται)."""
    saved = _saved(page)
    for k, (default, opts) in spec.items():
        if k in st.session_state:
            continue
        v = saved.get(k, default)
        if isinstance(default, (int, float)) and not isinstance(default, bool) and isinstance(v, (int, float)):
            v = type(default)(v)
        if isinstance(default, list) and not isinstance(v, list):
            v = default
        st.session_state[k] = v if _ok(v, opts) else default
    keys = st.session_state.setdefault(f"_ui_keys_{page}", [])
    keys.extend(k for k in spec if k not in keys)


def initial(page: str, key: str, default, opts=None):
    """Αποθηκευμένη τιμή για widget που παίρνει την αρχική του τιμή ως παράμετρο (default/index/value).
    Πιο σταθερό από το bind όταν το widget εμφανίζεται/εξαφανίζεται (π.χ. μέσα σε καρτέλα ή μετά από st.stop):
    το Streamlit δεν ξαναστέλνει στο browser τιμές του session_state που δεν άλλαξαν."""
    v = _saved(page).get(key, default)
    if isinstance(default, list) and not isinstance(v, list):
        v = default
    keys = st.session_state.setdefault(f"_ui_keys_{page}", [])
    if key not in keys:
        keys.append(key)
    return v if _ok(v, opts) else default


def ensure(key: str, options: list, default=None) -> None:
    """Αν η τιμή του key δεν υπάρχει στις τρέχουσες επιλογές (π.χ. δυναμική λίστα), βάζει την προεπιλογή."""
    if st.session_state.get(key) not in options:
        st.session_state[key] = default if default in options else (options[0] if options else None)


def persist(page: str) -> None:
    """Σώζει τις τρέχουσες τιμές (μόνο αν άλλαξαν). Κλειδιά που δεν εμφανίστηκαν σε αυτή την εκτέλεση κρατούν
    την προηγούμενη αποθηκευμένη τιμή."""
    uid = _uid()
    if not uid:
        return
    saved = _saved(page)
    cur = dict(saved)
    for k in st.session_state.get(f"_ui_keys_{page}", []):
        if k in st.session_state:
            cur[k] = st.session_state[k]
    if cur != saved:
        db.set_ui(uid, page, cur)
        st.session_state[f"_ui_saved_{page}"] = cur
