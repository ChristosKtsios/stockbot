
import streamlit as st

import db
import forecast as F
import ranking as K
from exchanges import EXCHANGES, exchange_of, label
from universes import UNIVERSES

user = st.session_state.user
st.title("💡 Προτάσεις μετοχών")
import legal  # noqa: E402
st.caption(legal.disclosure())
st.caption("Κατάταξη μετοχών με το κριτήριο που έχει την ισχυρότερη τεκμηρίωση, με έλεγχο ρίσκου, σε "
           f"**{len(EXCHANGES)} χρηματιστήρια**. Είναι **ιδέες για περαιτέρω έρευνα**, όχι επενδυτική συμβουλή.")

with st.expander("Πώς γίνεται η κατάταξη και πόσο αξιόπιστη είναι"):
    st.markdown("""
- **Κριτήριο:** η **ορμή 12 μηνών** (απόδοση των τελευταίων 12 μηνών χωρίς τον τελευταίο μήνα). Οι μετοχές με την ισχυρότερη ορμή τείνουν να συνεχίζουν να αποδίδουν καλύτερα από τις υπόλοιπες για μερικούς μήνες. Αυτό έχει τεκμηριωθεί σε πολλές αγορές και δεκαετίες (Jegadeesh & Titman 1993, Asness, Moskowitz & Pedersen 2013).
- **Δική μας δοκιμή:** το καλύτερο τρίτο των μετοχών απέδωσε 18,8% έναντι 14,5% (1999–2013) και 27,0% έναντι 22,6% (2014–2026). Οι μετοχές όμως ήταν λίγες (~19), οπότε το αποτέλεσμα **δεν είναι στατιστικά σίγουρο**.
- **Φίλτρο ρίσκου:** μετοχές με κίνδυνο πτώσης πάνω από 35% βγαίνουν από τις προτάσεις.
- **Ποιες μετοχές εξετάζονται:** οι μεγαλύτερες σε αξία (κεφαλαιοποίηση) κάθε χρηματιστηρίου, όπως τις δίνει τη στιγμή εκείνη το Yahoo Finance. Οι μεγάλες μετοχές έχουν συνήθως καλύτερη ρευστότητα.
- **Πολλά χρηματιστήρια μαζί:** η ορμή μετριέται στο τοπικό νόμισμα κάθε μετοχής, οπότε οι μεταβολές συναλλάγματος δεν περιλαμβάνονται.
- **Προσοχή:** η ορμή μπορεί να αναστραφεί απότομα, για παράδειγμα σε έξοδο από κρίση (Daniel & Moskowitz 2016). Θέλει διασπορά σε πολλές μετοχές και έλεγχο μία φορά τον μήνα.
""")

MODES = ["🏛️ Χρηματιστήρια", "📋 Έτοιμες λίστες δεικτών", "⭐ Η λίστα παρακολούθησης και οι μετοχές μου",
         "✏️ Δική μου λίστα"]
mode = st.segmented_control("Τι να εξεταστεί", MODES, default=MODES[0]) or MODES[0]
RISK = {"Συντηρητικό (15%)": 0.15, "Μέτριο (20%)": 0.20, "Επιθετικό (25%)": 0.25}


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def biggest(suffix: str, n: int):
    ex = exchange_of("X" + suffix) if suffix else exchange_of("X")
    got = K.top_stocks(ex, n)
    if got:
        return [g["symbol"] for g in got], True
    return K.fallback_list(ex), False


tickers, notes = [], []
if mode == MODES[0]:
    groups = {}
    for e in EXCHANGES:
        groups.setdefault(e.country.split(" ", 1)[-1], e)
    labels = [label(e) for e in EXCHANGES]
    default = [l for l in labels if "Αθηνών" in l]
    c1, c2 = st.columns([3, 1])
    chosen = c1.multiselect("Χρηματιστήρια (ένα ή περισσότερα)", labels, default=default,
                            placeholder="Διάλεξε χρηματιστήρια")
    n = c2.selectbox("Μετοχές ανά χρηματιστήριο", [20, 30, 50, 100], index=1,
                     help="Οι μεγαλύτερες σε κεφαλαιοποίηση")
    REGIONS = {"🇪🇺 Όλη η Ευρώπη": ("Europe/",), "🌎 Αμερική": ("America/",), "🌏 Ασία & Ωκεανία": ("Asia/", "Australia/", "Pacific/")}
    b = st.columns(len(REGIONS) + 1)
    for col, (name, tzs) in zip(b, REGIONS.items()):
        if col.button(name, width="stretch"):
            st.session_state["_regions"] = [label(e) for e in EXCHANGES if e.tz.startswith(tzs)]
            st.rerun()
    if "_regions" in st.session_state:
        chosen = st.session_state.pop("_regions")
        st.caption("Επιλέχθηκαν: " + ", ".join(c.split(" – ")[-1] for c in chosen))
    if len(chosen) * n > 600:
        st.warning(f"{len(chosen)} χρηματιστήρια × {n} μετοχές = {len(chosen) * n} μετοχές. "
                   "Θα πάρει αρκετή ώρα· σκέψου λιγότερες μετοχές ανά χρηματιστήριο.")
    with st.spinner("Εύρεση μεγαλύτερων μετοχών…"):
        for lab in chosen:
            ex = EXCHANGES[labels.index(lab)]
            ts, live = biggest(ex.suffix, n)
            tickers += ts
            if not live:
                notes.append(f"{ex.name}: " + ("χρησιμοποιήθηκε έτοιμη λίστα" if ts else "δεν βρέθηκαν μετοχές"))
elif mode == MODES[1]:
    uni = st.selectbox("Λίστα", list(UNIVERSES))
    tickers = UNIVERSES[uni]["tickers"]
    st.caption(UNIVERSES[uni]["note"])
elif mode == MODES[2]:
    tickers = sorted(set(db.get_watchlist(user["id"])) | {h["ticker"] for h in db.list_holdings(user["id"])})
else:
    txt = st.text_area("Σύμβολα (χωρισμένα με κόμμα ή αλλαγή γραμμής)", "AAPL, MSFT, OPAP.AT, SAP.DE, 7203.T")
    tickers = [t.strip().upper() for t in txt.replace("\n", ",").split(",") if t.strip()]

risk = st.selectbox("Προφίλ ρίσκου", list(RISK), index=1)
for nt in notes:
    st.caption("ℹ️ " + nt)
tickers = list(dict.fromkeys(tickers))
if len(tickers) < 3:
    st.info("Χρειάζονται τουλάχιστον 3 μετοχές για κατάταξη.")
    st.stop()
if len(tickers) < 10:
    st.caption("ℹ️ Με λιγότερες από 10 μετοχές η κατάταξη ορμής είναι ενδεικτική – η τεκμηρίωση αφορά μεγάλες ομάδες μετοχών.")


@st.cache_data(ttl=3600, show_spinner=False)
def run(tickers: tuple, tv: float):
    data = K.fetch_many(list(tickers), "2y")
    return K.rank(data, tv), len(data)


with st.spinner(f"Ανάλυση {len(tickers)} μετοχών…"):
    R, n_ok = run(tuple(tickers), RISK[risk])
if R.empty:
    st.error("Δεν βρέθηκαν δεδομένα για αυτές τις μετοχές.")
    st.stop()
R["Χρηματιστήριο"] = [exchange_of(t).country for t in R.ticker]
if n_ok < len(tickers):
    st.caption(f"Βρέθηκαν επαρκή δεδομένα (≥ 1 έτος) για {n_ok} από {len(tickers)} μετοχές.")

picks = R[R.category == "⭐ Πρόταση"]
st.subheader(f"⭐ Προτάσεις ({len(picks)} από {len(R)})")
if picks.empty:
    st.info("Καμία μετοχή δεν πληροί τώρα και την ισχυρή ορμή και το φίλτρο ρίσκου.")
top = picks.head(12)
cols = st.columns(4)
for i, r in enumerate(top.itertuples()):
    with cols[i % 4].container(border=True):
        st.markdown(f"**{r.ticker}** · {r.Χρηματιστήριο}")
        st.metric("Ορμή 12 μηνών", f"{r.mom_12_1:+.0%}",
                  f"κορυφαίο {1 - r.momentum_pct:.0%}" if r.momentum_pct < 1 else "1η θέση",
                  delta_color="off", delta_arrow="off")
        st.caption(f"Κίνδυνος πτώσης {F.risk_text(r.drop_risk)} · προτ. θέση {r.exposure:.0%} · "
                   f"{'πάνω' if r.above_sma200 else 'κάτω'} από SMA200")
        if st.button("Ανάλυση", key=f"an{r.ticker}", width="stretch"):
            st.session_state.open_ticker = r.ticker
            st.switch_page("views/analyze.py")
if len(picks) > 12:
    st.caption(f"…και άλλες {len(picks) - 12} στον πίνακα παρακάτω.")

st.subheader("Όλη η κατάταξη")
f1, f2 = st.columns(2)
only_picks = f1.toggle("Μόνο προτάσεις")
markets = f2.multiselect("Φίλτρο χρηματιστηρίου", sorted(R["Χρηματιστήριο"].unique()), placeholder="Όλα")
V = R[R.category == "⭐ Πρόταση"] if only_picks else R
if markets:
    V = V[V["Χρηματιστήριο"].isin(markets)]
show = V.rename(columns={"ticker": "Μετοχή", "category": "Κατηγορία", "price": "Τιμή", "mom_12_1": "Ορμή 12μ",
                         "ret_1m": "Απόδοση 1μ", "from_high": "Από υψηλό 52εβδ", "drop_risk": "Κίνδυνος πτώσης",
                         "exposure": "Προτ. θέση", "vol": "Μεταβλητότητα", "momentum_pct": "Κατάταξη"})
st.dataframe(show[["Μετοχή", "Χρηματιστήριο", "Κατηγορία", "Ορμή 12μ", "Κατάταξη", "Κίνδυνος πτώσης",
                   "Προτ. θέση", "Μεταβλητότητα", "Απόδοση 1μ", "Από υψηλό 52εβδ", "Τιμή"]],
             hide_index=True, width="stretch",
             column_config={c: st.column_config.NumberColumn(format="percent") for c in
                            ["Ορμή 12μ", "Κίνδυνος πτώσης", "Μεταβλητότητα", "Απόδοση 1μ", "Από υψηλό 52εβδ"]} |
                           {"Κατάταξη": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
                            "Προτ. θέση": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
                            "Τιμή": st.column_config.NumberColumn(format="%.2f")})
st.download_button("Λήψη πίνακα (CSV)", show.to_csv(index=False).encode("utf-8-sig"),
                   file_name="katataxi_metoxon.csv", mime="text/csv", icon=":material/download:")
st.caption(f"Δεδομένα έως {R.date.max()}. Οι λίστες μεγαλύτερων μετοχών ανανεώνονται κάθε μέρα και η κατάταξη κάθε ώρα.")
