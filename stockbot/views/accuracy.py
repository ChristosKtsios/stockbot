import pandas as pd
import streamlit as st

import db
import ranking as K

st.title("🎯 Ακρίβεια προγνώσεων")
st.caption("Κάθε πρόγνωση που βγάζει η εφαρμογή καταγράφεται. Μετά από 20 ημέρες συναλλαγών ελέγχεται αν η "
           "πραγματική τιμή έπεσε μέσα στο εύρος που είχε προβλεφθεί. Στόχος: ~68% και ~95%.")

L = pd.DataFrame(db.list_forecasts())
if L.empty:
    st.info("Δεν υπάρχουν ακόμα καταγεγραμμένες προγνώσεις. Καταγράφονται αυτόματα όταν κάνεις ανάλυση ή ανοίγεις "
            "τη σελίδα «Οι μετοχές μου».")
    st.stop()
L["data_date"] = pd.to_datetime(L.data_date)
due = L[L.data_date <= pd.Timestamp.today() - pd.Timedelta(days=29)]
st.metric("Καταγεγραμμένες προγνώσεις", len(L), f"{len(due)} έτοιμες για έλεγχο", delta_color="off", delta_arrow="off")
if due.empty:
    st.info("Καμία πρόγνωση δεν είναι ακόμα αρκετά παλιά (χρειάζονται 20 ημέρες συναλλαγών).")
    st.stop()


@st.cache_data(ttl=3600, show_spinner=False)
def prices(tickers: tuple):
    return {t: d.Close for t, d in K.fetch_many(list(tickers), "2y").items()}


P = prices(tuple(sorted(due.ticker.unique())))
rows = []
for r in due.itertuples():
    c = P.get(r.ticker)
    if c is None:
        continue
    after = c[c.index > r.data_date]
    if len(after) < 20:
        continue
    real = float(after.iloc[19])
    rows.append(dict(Μετοχή=r.ticker, Ημερομηνία=r.data_date.date(), Τιμή=r.price, **{"Τιμή μετά 20ημ": real},
                     **{"Εντός 68%": r.lo68 <= real <= r.hi68, "Εντός 95%": r.lo95 <= real <= r.hi95},
                     **{"Κίνδυνος": r.drop_risk, "Πτώση >10%": float(after.iloc[:20].min()) < r.price * 0.9}))
E = pd.DataFrame(rows)
if E.empty:
    st.info("Δεν βρέθηκαν ακόμα τιμές για έλεγχο.")
    st.stop()
c1, c2, c3 = st.columns(3)
c1.metric("Εντός εύρους 68%", f"{E['Εντός 68%'].mean():.0%}", "στόχος 68%", delta_color="off", delta_arrow="off")
c2.metric("Εντός εύρους 95%", f"{E['Εντός 95%'].mean():.0%}", "στόχος 95%", delta_color="off", delta_arrow="off")
c3.metric("Πτώσεις >10%", f"{E['Πτώση >10%'].mean():.0%}", f"προβλέφθηκε {E['Κίνδυνος'].mean():.0%}",
          delta_color="off", delta_arrow="off")
if len(E) < 30:
    st.caption("Με λίγους ελέγχους τα ποσοστά έχουν μεγάλη αβεβαιότητα.")
st.dataframe(E.sort_values("Ημερομηνία", ascending=False), hide_index=True, width="stretch",
             column_config={"Κίνδυνος": st.column_config.NumberColumn(format="percent")})
