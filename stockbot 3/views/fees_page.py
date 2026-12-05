import pandas as pd
import plotly.express as px
import streamlit as st

import fees as Fe
from exchanges import CRYPTO, EXCHANGES, label
from prefs import broker_for_user

user = st.session_state.user
st.title("🏦 Προμήθειες & κόστος συναλλαγών")
st.caption(f"Σύγκριση κόστους ανά χρηματιστηριακή. Στοιχεία: {Fe.UPDATED}. Οι χρεώσεις αλλάζουν και πολλές "
           "ελληνικές χρηματιστηριακές τις διαπραγματεύονται, οπότε **επιβεβαίωσε πάντα στον τιμοκατάλογό τους** "
           "πριν ανοίξεις λογαριασμό.")

_EX = EXCHANGES + [CRYPTO]
labels = [label(e) for e in _EX]
c1, c2, c3 = st.columns(3)
ex = _EX[labels.index(c1.selectbox("Πού θα αγοράζεις;", labels))]
market = "crypto" if ex is CRYPTO else Fe.market_of("X" + ex.suffix if ex.suffix else "X")
amount = c2.number_input("Ποσό ανά συναλλαγή (€)", 50.0, 1_000_000.0, 2_000.0, 100.0)
trades = c3.number_input("Συναλλαγές τον χρόνο (αγορές + πωλήσεις)", 1, 1000, 12)
avg = st.slider("Μέση αξία χαρτοφυλακίου (€) – για χρεώσεις φύλαξης", 0, 500_000, 10_000, 1_000)
st.caption(f"Κατηγορία κόστους: **{Fe.MARKETS[market]}**")

mine = broker_for_user(user["id"])
extra = [mine] if mine is not None and mine.key == "custom" else []
rows = Fe.compare(market, amount, trades, avg, extra=extra)
avail = [r for r in rows if r["available"]]
if not avail:
    st.warning("Καμία από τις χρηματιστηριακές της λίστας δεν προσφέρει αυτή την αγορά.")
    st.stop()
best = avail[0]
c1, c2, c3 = st.columns(3)
c1.metric("🏆 Φθηνότερη", best["name"], f"{best['annual']:,.0f}€ τον χρόνο", delta_color="off", delta_arrow="off")
if mine:
    me = next((r for r in rows if r["key"] == mine.key), None)
    if me and me["available"]:
        c2.metric("Η δική σου", mine.name, f"{me['annual']:,.0f}€ τον χρόνο", delta_color="off", delta_arrow="off")
        if me["key"] != best["key"]:
            c3.metric("Πιθανή εξοικονόμηση", f"{me['annual'] - best['annual']:,.0f}€ / χρόνο")
    elif me:
        c2.warning(f"Η {mine.name} δεν προσφέρει αυτή την αγορά.")
else:
    c2.info("Όρισε τη χρηματιστηριακή σου στη σελίδα «Λογαριασμός» για σύγκριση.")

T = pd.DataFrame([{"Χρηματιστηριακή": r["name"], "Τύπος": r["kind"], "Αγορά": r["buy"], "Πώληση": r["sell"],
                   "Αγορά+πώληση": r["round_trip"], "% του ποσού": r["round_trip_pct"], "Ετήσιο κόστος": r["annual"],
                   "Πρόσβαση ΧΑ": r["athex_access"]} for r in avail])
st.dataframe(T, hide_index=True, width="stretch",
             column_config={c: st.column_config.NumberColumn(format="%.2f €") for c in
                            ["Αγορά", "Πώληση", "Αγορά+πώληση", "Ετήσιο κόστος"]} |
                           {"% του ποσού": st.column_config.NumberColumn(format="percent")})
fig = px.bar(T, x="Ετήσιο κόστος", y="Χρηματιστηριακή", orientation="h", text_auto=".0f",
             color_discrete_sequence=["#4575b4"])
fig.update_layout(height=60 + 38 * len(T), margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(autorange="reversed"),
                  xaxis_title="€ τον χρόνο")
st.plotly_chart(fig, width="stretch")
na = [r["name"] for r in rows if not r["available"]]
if na:
    st.caption("Δεν προσφέρουν αυτή την αγορά (ή δεν βρέθηκαν χρεώσεις): " + ", ".join(na))

st.markdown("#### Τι περιλαμβάνεται")
st.markdown(f"""
- **Προμήθεια της χρηματιστηριακής** (ποσοστό, ελάχιστη ή σταθερή χρέωση).
- **Μετατροπή νομίσματος**, όταν αγοράζεις σε δολάρια ή άλλο νόμισμα με λογαριασμό σε ευρώ.
- **Χρηματιστήριο Αθηνών:** τέλη χρηματιστηρίου/εκκαθάρισης {Fe.ATHEX_FEE_PCT:.4%} + {Fe.ATHEX_FEE_PER_TICKET:.2f}€ ανά τίτλο + {Fe.ATHEX_FEE_PER_ORDER:.2f}€ ανά εντολή, και **φόρος πώλησης {Fe.GR_SALES_TAX:.1%}** στις πωλήσεις.
- **ΗΠΑ:** μικρά ρυθμιστικά τέλη στις πωλήσεις (SEC, FINRA).
- **Φύλαξη:** όπου υπάρχει ετήσια χρέωση φύλαξης (π.χ. Saxo).
- **Δεν περιλαμβάνονται:** spread (διαφορά τιμής αγοράς/πώλησης), χρεώσεις κατάθεσης/ανάληψης, αδράνειας, φόροι μερισμάτων.
""")
with st.expander("Σημειώσεις & πηγές ανά χρηματιστηριακή"):
    for b in Fe.BROKERS:
        st.markdown(f"**{b.name}** — {b.notes}  \n<small>Πηγή: {b.source}</small>", unsafe_allow_html=True)
st.info("Η φθηνότερη δεν είναι πάντα η καλύτερη: έλεγξε και εποπτεία (ΕΚ, CySEC, BaFin, Central Bank of Ireland), "
        "προστασία επενδυτών, φορολογικές βεβαιώσεις για την Ελλάδα και αν προσφέρει τις αγορές που θέλεις.")
