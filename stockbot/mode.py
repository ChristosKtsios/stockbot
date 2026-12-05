"""Απλή ή προχωρημένη προβολή (αποθηκεύεται ανά χρήστη)."""
import streamlit as st

import db

SIMPLE, PRO = "🙂 Απλή", "🧠 Προχωρημένη"


def current() -> str:
    if "_ui_mode" not in st.session_state:
        u = st.session_state.get("user")
        v = db.get_setting(u["id"], "ui_mode") if u else None
        st.session_state["_ui_mode"] = PRO if v == "pro" else SIMPLE
    return st.session_state["_ui_mode"]


def is_simple() -> bool:
    return False          # μία προβολή για όλους: η πλήρης (προχωρημένη)


def selector() -> None:
    """Διακόπτης στο sidebar."""
    cur = current()
    v = st.segmented_control("Προβολή", [SIMPLE, PRO], default=cur, key="_ui_mode_sel", width="stretch",
                             help="Απλή: τα βασικά, για να ξεκινήσεις. Προχωρημένη: όλα τα εργαλεία και οι δείκτες.")
    if v and v != cur:
        st.session_state["_ui_mode"] = v
        u = st.session_state.get("user")
        if u:
            db.set_setting(u["id"], "ui_mode", "pro" if v == PRO else "simple")
        st.rerun()
