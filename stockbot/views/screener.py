"""Screener: φίλτραρε μετοχές με θεμελιώδη κριτήρια."""
import streamlit as st

import uistate

import fundamentals as FU
import legal

st.title("🔎 Screener μετοχών")
st.caption("Βρες μετοχές με τα κριτήρια που θέλεις. Είναι **φίλτρο δεδομένων**, όχι σύσταση – κάθε αποτέλεσμα θέλει "
           "δική σου ανάλυση. Πατάς μια γραμμή για να την ανοίξεις.")

PRESETS = {
    "Ελεύθερο": {},
    "Μεγάλες εταιρείες": dict(mcap=200e9),
    "Υψηλό μέρισμα (≥4%)": dict(mcap=2e9, div=0.04),
    "Φθηνές (P/E ≤ 15)": dict(mcap=2e9, pe=15.0),
    "Ποιότητα (ROE ≥ 20%)": dict(mcap=10e9, roe=0.20),
}
SORT = {"Κεφαλαιοποίηση": "intradaymarketcap", "Μεταβολή ημέρας": "percentchange",
        "Μερισματική απόδοση": "forward_dividend_yield", "Απόδοση 52 εβδ.": "fiftytwowkpercentchange"}
uistate.bind("screener", {"scr_preset": ("Ελεύθερο", list(PRESETS)), "scr_region": (list(FU.REGIONS)[0], list(FU.REGIONS)),
                          "scr_sectors": ([], list(FU.SECTORS)), "scr_sort": ("Κεφαλαιοποίηση", list(SORT))})
c0, c1 = st.columns([2, 3])
preset = PRESETS[c0.selectbox("Έτοιμα φίλτρα", list(PRESETS), key="scr_preset")]
region = c1.selectbox("Αγορά", list(FU.REGIONS), format_func=FU.REGIONS.get, key="scr_region")
f1, f2, f3, f4 = st.columns(4)
sectors = f1.multiselect("Κλάδοι", list(FU.SECTORS), format_func=FU.SECTORS.get, placeholder="Όλοι", key="scr_sectors")
MC = {"Όλες": 0, "> 300 εκ. $": 3e8, "> 2 δισ. $": 2e9, "> 10 δισ. $": 1e10, "> 200 δισ. $": 2e11}
mc_def = next((k for k, v in MC.items() if v == preset.get("mcap", 0)), "Όλες")
mcap = MC[f2.selectbox("Κεφαλαιοποίηση", list(MC), index=list(MC).index(mc_def))]
pe = f3.number_input("Μέγιστο P/E (0 = όλα)", min_value=0.0, value=float(preset.get("pe", 0.0)), step=5.0)
div = f4.number_input("Ελάχιστη μερ. απόδοση %", min_value=0.0, value=float(preset.get("div", 0.0)) * 100, step=0.5) / 100
roe = preset.get("roe")
sort = SORT[st.segmented_control("Ταξινόμηση", list(SORT), key="scr_sort") or "Κεφαλαιοποίηση"]


@st.cache_data(ttl=900, show_spinner=False)
def run(region, sectors, mcap, pe, div, roe, sort):
    return FU.screen(region, list(sectors) or None, mcap, pe or None, div, roe, sort)


try:
    with st.spinner("Αναζήτηση…"):
        R = run(region, tuple(sectors), mcap, pe, div, roe, sort)
except Exception as e:
    R = None
    st.error(f"Το screener δεν απάντησε: {e}")
if R is not None and not R.empty:
    st.caption(f"{len(R)} αποτελέσματα")
    ev = st.dataframe(
        R, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", key="scr",
        column_config={"Τιμή": st.column_config.NumberColumn(format="%.2f"),
                       "Μεταβολή %": st.column_config.NumberColumn(format="percent"),
                       "Κεφαλαιοποίηση": st.column_config.NumberColumn(format="compact"),
                       "P/E": st.column_config.NumberColumn(format="%.1f"),
                       "Μερ. απόδοση": st.column_config.NumberColumn(format="percent"),
                       "52 εβδ. %": st.column_config.NumberColumn(format="percent")})
    if ev and ev.selection.rows:
        st.session_state.open_ticker = R.iloc[ev.selection.rows[0]]["Σύμβολο"]
        st.switch_page("views/analyze.py")
    st.download_button("⬇️ Λήψη CSV", R.to_csv(index=False).encode("utf-8-sig"), "screener.csv", "text/csv")
elif R is not None:
    st.info("Καμία μετοχή δεν ταιριάζει – χαλάρωσε τα φίλτρα.")
st.caption(legal.disclosure(source="Yahoo Finance screener") + " Κεφαλαιοποίηση σε USD.")

uistate.persist("screener")
