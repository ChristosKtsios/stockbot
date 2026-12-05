"""Αρχική σελίδα: εικόνα των αγορών με μια ματιά."""
from datetime import datetime

import streamlit as st

import uistate

import db
import market as M
import plotting
from universes import UNIVERSES

user = st.session_state.user
st.title("🌍 Αγορές")
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
st.caption("Τιμές από Yahoo Finance: Αθήνα/Ευρώπη με καθυστέρηση ~15 λεπτών, ΗΠΑ και κρύπτο σχεδόν ζωντανά. "
           "Πάτα σε μια γραμμή για πλήρη ανάλυση.")


# ------------------------------ καλωσόρισμα για νέους χρήστες ------------------------------
if not db.get_setting(user["id"], "welcome_done") and not db.get_watchlist(user["id"]) \
        and not db.list_holdings(user["id"]):
    with st.container(border=True):
        st.markdown("### 👋 Καλώς ήρθες! Ξεκίνα σε 3 βήματα")
        w1, w2, w3 = st.columns(3)
        with w1:
            st.markdown("**1. Ψάξε μια μετοχή**  \nΓράψε όνομα ή σύμβολο στην αναζήτηση αριστερά (π.χ. *Apple*, *BTC*). "
                        "Θα δεις διάγραμμα, πρόγνωση και πόσο να επενδύσεις.")
        with w2:
            st.markdown("**2. Φτιάξε τη λίστα σου**  \nΣτην ανάλυση πάτα «Προσθήκη στη λίστα παρακολούθησης». "
                        "Στο «⭐ Η λίστα μου» βάζεις και ειδοποιήσεις τιμής.")
        with w3:
            st.markdown("**3. Ειδοποιήσεις στο κινητό**  \nΣτο «Λογαριασμός & ειδοποιήσεις» σύνδεσε την εφαρμογή ntfy ή "
                        "το Telegram, για να μαθαίνεις πότε να αγοράσεις ή να πουλήσεις.")
        if st.button("Κατάλαβα, μην το ξαναδείξεις", key="welcome_ok"):
            db.set_setting(user["id"], "welcome_done", "1")
            st.rerun()


@st.cache_data(ttl=600, show_spinner=False)
def load(symbols: tuple, period: str = "3mo"):
    return M.download(list(symbols), period)


def open_analysis(sym: str):
    st.session_state.open_ticker = sym
    st.switch_page("views/analyze.py")


COLS = {
    "Τιμή": st.column_config.NumberColumn(format="%.2f"),
    "Μεταβολή": st.column_config.NumberColumn(format="%+.2f"),
    "Μεταβολή %": st.column_config.NumberColumn(format="percent"),
    "1 μήνας %": st.column_config.NumberColumn(format="percent"),
    "Υψηλό ημέρας": st.column_config.NumberColumn(format="%.2f"),
    "Χαμηλό ημέρας": st.column_config.NumberColumn(format="%.2f"),
    "Τελ. 30 ημέρες": st.column_config.LineChartColumn(width="small"),
}


def table(q, key):
    if q.empty:
        st.info("Δεν ήταν δυνατή η λήψη τιμών αυτή τη στιγμή.")
        return
    show = q[["Όνομα", "Τιμή", "Μεταβολή", "Μεταβολή %", "1 μήνας %", "Τελ. 30 ημέρες", "Χαμηλό ημέρας",
              "Υψηλό ημέρας", "Ημερομηνία"]]
    ev = st.dataframe(show.style.map(lambda v: f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777777'}",
                                     subset=["Μεταβολή", "Μεταβολή %", "1 μήνας %"]),
                      hide_index=True, width="stretch", column_config=COLS, key=key,
                      on_select="rerun", selection_mode="single-row")
    if ev and ev.selection.rows:
        open_analysis(q.iloc[ev.selection.rows[0]]["Σύμβολο"])


# ------------------------------ βασικές αγορές ------------------------------
all_syms = tuple(s for g in M.GROUPS.values() for s, _ in g)
names = {s: n for g in M.GROUPS.values() for s, n in g}

uistate.bind("markets", {"auto_refresh": (True, None), "mk_uni": ("🇺🇸 Dow Jones 30", None)})
auto = st.toggle("🔄 Αυτόματη ανανέωση κάθε λεπτό", key="auto_refresh",
                 help="Ανανεώνει τις τιμές χωρίς να ξαναφορτώνεις τη σελίδα (με την καθυστέρηση της πηγής).")


@st.fragment(run_every=60 if auto else None)
def live_board():
    data = load(all_syms) if not auto else load_live(all_syms)
    st.caption(("🟢 Αυτόματη ανανέωση ενεργή · " if auto else "⏸️ Αυτόματη ανανέωση κλειστή · ")
               + f"τελευταία ανάγνωση τιμών {datetime.now(ATH):%H:%M:%S} (ώρα Ελλάδας)")
    # μικρή «ταινία» με τα σημαντικότερα
    strip = ["^GSPC", "^IXIC", "^STOXX50E", "GD.AT", "BTC-EUR", "EURUSD=X", "GC=F"]
    qs = M.quote_table({s: data[s] for s in strip if s in data}, names)
    for i0 in range(0, len(qs), 4):
        part = qs.iloc[i0:i0 + 4]
        cols = st.columns(4)
        for col, (_, r) in zip(cols, part.iterrows()):
            col.metric(r["Όνομα"], f"{r['Τιμή']:,.2f}", f"{r['Μεταβολή %']:+.2%}", chart_data=r["Τελ. 30 ημέρες"],
                       chart_type="area", border=True)

    tabs = st.tabs(list(M.GROUPS))
    for tab, (g, items) in zip(tabs, M.GROUPS.items()):
        with tab:
            table(M.quote_table({s: data[s] for s, _ in items if s in data}, names), key=f"t_{g}")



@st.cache_data(ttl=55, show_spinner=False)
def load_live(symbols: tuple):
    return M.download(list(symbols), "3mo")


live_board()

# ------------------------------ μετοχές: χάρτης & κινήσεις ------------------------------
st.subheader("📊 Μετοχές σήμερα")
mine = sorted(set(db.get_watchlist(user["id"])) | {h["ticker"] for h in db.list_holdings(user["id"])})
opts = list(UNIVERSES) + (["⭐ Η λίστα μου"] if mine else [])
uistate.ensure("mk_uni", opts, "🇺🇸 Dow Jones 30")
uni = st.selectbox("Λίστα", opts, key="mk_uni")
syms = tuple(mine if uni == "⭐ Η λίστα μου" else UNIVERSES[uni]["tickers"])
with st.spinner(f"Φόρτωση {len(syms)} μετοχών…"):
    sdata = load(syms, "1mo")
mv = M.movers(sdata)
if mv:
    q_all = M.quote_table(sdata)
    q_all["Τζίρος"] = [float(sdata[s].Close.iloc[-1] * sdata[s].Volume.iloc[-1]) for s in q_all["Σύμβολο"]]
    st.plotly_chart(plotting.sparkline_heatmap(q_all), width="stretch", config={"displaylogo": False})
    st.caption("Μέγεθος = τζίρος ημέρας · χρώμα = μεταβολή ημέρας.")
    c1, c2, c3 = st.columns(3)
    for col, (title, q) in zip((c1, c2, c3), mv.items()):
        with col:
            st.markdown(f"**{ {'Κερδισμένες': '🟢', 'Χαμένες': '🔴', 'Πιο ενεργές': '🔥'}[title]} {title}**")
            ev = st.dataframe(q[["Σύμβολο", "Τιμή", "Μεταβολή %"]], hide_index=True, width="stretch",
                              column_config=COLS, key=f"mv_{title}", on_select="rerun", selection_mode="single-row")
            if ev and ev.selection.rows:
                open_analysis(q.iloc[ev.selection.rows[0]]["Σύμβολο"])
else:
    st.info("Δεν ήταν δυνατή η λήψη τιμών για αυτή τη λίστα.")

st.caption("⚠️ Μόνο πληροφόρηση και ανάλυση – δεν γίνονται συναλλαγές. Όχι επενδυτική συμβουλή.")

uistate.persist("markets")
