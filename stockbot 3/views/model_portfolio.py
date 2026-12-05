import json
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import crypto as CR
import db
import fees as Fe
import forecast as F
import fx
import portfolio_engine as PE
import ranking as K
from exchanges import EXCHANGES, exchange_of, label
from prefs import broker_for_user
from universes import UNIVERSES

user = st.session_state.user
st.title("🧺 Προτεινόμενο χαρτοφυλάκιο")
import legal  # noqa: E402
if legal.public_mode():
    st.error("Η σελίδα δεν είναι διαθέσιμη στη δημόσια έκδοση.")
    st.stop()
st.caption(legal.disclosure())
st.caption("Ποιες μετοχές και πόσα χρήματα στην καθεμία, με κανόνες που επιλέχθηκαν με δεδομένα 1999–2013 και "
           "επιβεβαιώθηκαν στα 2014–2026. Είναι αποτέλεσμα υπολογισμών, **όχι** επενδυτική συμβουλή – "
           "επένδυσε μόνο χρήματα που αντέχεις να χάσεις.")

with st.expander("Οι κανόνες και τι έδειξαν οι έλεγχοι"):
    st.markdown("""
1. **Επιλογή:** κάθε τέλος μήνα, οι μετοχές του **καλύτερου 1/3 σε ορμή 12 μηνών**, με ίσα ποσά.
2. **Πόσα σε μετοχές:** η συνολική έκθεση ρυθμίζεται ώστε η **μεταβλητότητα του χαρτοφυλακίου** να μένει στο προφίλ σου. Αλλάζει μόνο όταν η διαφορά είναι ≥10 μονάδες. Τα υπόλοιπα μένουν μετρητά.
3. **Φίλτρο αγοράς:** όταν οι ίδιες οι μετοχές της λίστας (με ίσα βάρη) είναι κάτω από τον μέσο όρο 200 ημερών, η έκθεση μειώνεται στο μισό.

| (κόστος 0,1% ανά κίνηση) | Sharpe 1999–2013 | Sharpe 2014–2026 | Μέγ. πτώση | Απόδοση/έτος |
|---|---|---|---|---|
| Ίσα βάρη σε όλες (κράτηση) | 0,65 | 0,99 | −55% / −43% | 15,4% / 22,8% |
| **Αυτοί οι κανόνες** | **0,95** | **1,06** | **−27% / −25%** | 15,9% / 19,1% |

Το όφελος είναι **λιγότερο ρίσκο για παρόμοια απόδοση**, όχι μεγαλύτερο κέρδος. Οι έλεγχοι έγιναν σε ~19 μεγάλες μετοχές ΗΠΑ.
""")

# ------------------------------ επιλογές ------------------------------
MODES = ["🏛️ Χρηματιστήριο", "📋 Έτοιμη λίστα", "⭐ Οι μετοχές μου + λίστα παρακολούθησης", "✏️ Δική μου λίστα"]
mode = st.segmented_control("Από ποιες μετοχές", MODES, default=MODES[0]) or MODES[0]
labels = [label(e) for e in EXCHANGES]
tickers = []
if mode == MODES[0]:
    c1, c2 = st.columns([3, 1])
    ex = EXCHANGES[labels.index(c1.selectbox("Χρηματιστήριο", labels, index=next(
        (i for i, l in enumerate(labels) if "NYSE" in l), 0),
        help="Η Revolut προσφέρει κυρίως μετοχές ΗΠΑ – διάλεξε NYSE / NASDAQ"))]
    n = c2.selectbox("Μεγαλύτερες μετοχές", [20, 30, 50], index=1)

    @st.cache_data(ttl=24 * 3600, show_spinner=False)
    def biggest(suffix, n):
        e = exchange_of("X" + suffix) if suffix else exchange_of("X")
        return [g["symbol"] for g in K.top_stocks(e, n)] or K.fallback_list(e)
    tickers = biggest(ex.suffix, n)
elif mode == MODES[1]:
    uni = st.selectbox("Λίστα", list(UNIVERSES))
    tickers = UNIVERSES[uni]["tickers"]
elif mode == MODES[2]:
    tickers = sorted(set(db.get_watchlist(user["id"])) | {h["ticker"] for h in db.list_holdings(user["id"])})
else:
    txt = st.text_area("Σύμβολα", "AAPL, MSFT, NVDA, ASML.AS, SAP.DE, MC.PA, NOVO-B.CO, OPAP.AT, ETE.AT")
    tickers = [t.strip().upper() for t in txt.replace("\n", ",").split(",") if t.strip()]

c1, c2, c3 = st.columns(3)
capital = c1.number_input("Ποσό (€)", 10.0, 10_000_000.0, 200.0, 50.0)
RISK = {"Συντηρητικό (15%)": 0.15, "Μέτριο (20%)": 0.20, "Επιθετικό (25%)": 0.25}
tv = RISK[c2.selectbox("Προφίλ ρίσκου", list(RISK), index=1)]
_mine = broker_for_user(user["id"])
_blist = Fe.BROKERS + ([_mine] if _mine is not None and _mine.key == "custom" else [])
_names = [b.name for b in _blist]
_def = _names.index(_mine.name) if _mine is not None and _mine.name in _names else _names.index("Trading 212")
platform = _blist[_names.index(c3.selectbox("Πλατφόρμα", _names, index=_def))]

# ------------------------------ πυρήνας ETF + δορυφόρος (RESEARCH.md §15) ------------------------------
CORE = {"70% ETF + 30% κανόνες (προτείνεται)": 0.70, "50% ETF + 50% κανόνες": 0.50, "0% ETF (μόνο κανόνες)": 0.0}
core = CORE[st.radio("Μοίρασμα", list(CORE), horizontal=True,
                     help="Το ETF παγκόσμιων μετοχών (π.χ. VWCE στο Xetra, σε €) δίνει την απόδοση της αγοράς με "
                          "1 αγορά και 0,14%/έτος. Στον έλεγχο 2014–2021 το 70/30 είχε Sharpe 1,00 έναντι 0,80 της "
                          "αγοράς, με μικρότερη πτώση.")]
CRY = {"0% κρύπτο": 0.0, "5% κρύπτο (BTC/ETH)": 0.05, "10% κρύπτο (BTC/ETH)": 0.10}
crypto_share = CRY[st.radio("Κρυπτονομίσματα", list(CRY), horizontal=True,
                            help="Μέρος του ποσού σε Bitcoin/Ethereum με τους κανόνες ρίσκου των κρύπτο (RESEARCH.md §16). "
                                 "Πάνω από 10% δεν προτείνεται: τα κρύπτο έχουν πέσει >75% αρκετές φορές.")]
total_capital = capital
crypto_cap = round(total_capital * crypto_share, 2)
capital = round(max(total_capital * (1 - core) - crypto_cap, 0.0), 2)
if core:
    st.success(f"**Πυρήνας:** αγόρασε **{total_capital * core:,.2f} €** σε ETF παγκόσμιων μετοχών "
               "(π.χ. **VWCE**, Vanguard FTSE All-World Acc, ISIN IE00BK5BQT80, γραμμή Xetra σε € → χωρίς χρέωση "
               "μετατροπής) και **κράτα το**. Οι κανόνες μετοχών παρακάτω αφορούν τα υπόλοιπα "
               f"**{capital:,.2f} €**.")


@st.cache_data(ttl=3600, show_spinner=False)
def load_crypto():
    return K.fetch_many(["BTC-EUR", "ETH-EUR"], "5y")


if crypto_cap:
    st.subheader(f"🪙 Κρύπτο: {crypto_cap:,.2f} €")
    cdata = load_crypto()
    rows = []
    for t in ("BTC-EUR", "ETH-EUR"):
        if t not in cdata:
            continue
        fc_c = F.forecast(cdata[t], tv)
        amt = crypto_cap / 2 * fc_c["exposure"]
        rows.append({"Νόμισμα": CR.TESTED[CR.coin(t)], "Τιμή (€)": fc_c["price"], "Θέση": fc_c["exposure"],
                     "Ποσό (€)": amt, "Μετρητά (€)": crypto_cap / 2 - amt,
                     "Τάση": "🟢 πάνω από ΚΜΟ200" if float(cdata[t].Close.iloc[-1]) > float(cdata[t].Close.tail(200).mean()) else "🔴 κάτω από ΚΜΟ200",
                     "Κίνδυνος >10% (20 ημ.)": F.risk_text(fc_c["drop_risk"])})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={
            "Τιμή (€)": st.column_config.NumberColumn(format="%.2f €"), "Θέση": st.column_config.NumberColumn(format="percent"),
            "Ποσό (€)": st.column_config.NumberColumn(format="%.2f €"), "Μετρητά (€)": st.column_config.NumberColumn(format="%.2f €")})
        st.caption("Κανόνες: διπλάσιος στόχος ρίσκου και 0% κάτω από τον μέσο όρο 200 ημερών. Αλλαγές ~15–20 φορές τον χρόνο, "
                   "άρα το κόστος μετράει: στη Revolut X είναι 0–0,09% ανά κίνηση, στην κανονική εφαρμογή Revolut 1,49% "
                   "(Standard). Θα σου έρθει ειδοποίηση όταν αλλάξει η θέση, αν προσθέσεις BTC-EUR/ETH-EUR στη λίστα παρακολούθησης.")
    else:
        st.warning("Δεν ήταν δυνατή η λήψη τιμών για BTC/ETH αυτή τη στιγμή.")
if capital < 10:
    st.info("Δεν μένει ποσό για τους κανόνες μετοχών.")
    st.stop()
tickers = [t for t in dict.fromkeys(tickers) if not CR.is_crypto(t)]   # τα κρύπτο έχουν δικούς τους κανόνες (παραπάνω)
if len(tickers) < 6:
    st.info("Χρειάζονται τουλάχιστον 6 μετοχές (ιδανικά 20+) για να έχει νόημα η επιλογή του καλύτερου 1/3.")
    st.stop()


@st.cache_data(ttl=3600, show_spinner=False)
def load(tickers: tuple):
    return K.fetch_many(list(tickers), "5y")


with st.spinner(f"Υπολογισμός για {len(tickers)} μετοχές…"):
    data = load(tuple(tickers))
if len(data) < 6:
    st.error("Δεν βρέθηκαν αρκετά δεδομένα (≥ 1 έτος) για αυτές τις μετοχές.")
    st.stop()
rates = fx.rates_to_eur([fx.currency_of(t) for t in data])
px_eur = {t: fx.to_eur(float(d["Close"].iloc[-1]), fx.currency_of(t), rates) for t, d in data.items()}

# ------------------------------ ποια παραλλαγή συμφέρει μετά το κόστος ------------------------------
VARIANTS = [("Πλήρης: καλύτερο 1/3, μηνιαία, έκθεση καθημερινά", None, "M", True),
            ("8 μετοχές, μηνιαία", 8, "M", False), ("5 μετοχές, μηνιαία", 5, "M", False),
            ("3 μετοχές, μηνιαία", 3, "M", False), ("5 μετοχές, ανά τρίμηνο", 5, "Q", False),
            ("3 μετοχές, ανά τρίμηνο", 3, "Q", False)]
markets = pd.Series([Fe.market_of(t) for t in data]).value_counts()
mkt = markets.index[0]


@st.cache_data(ttl=3600, show_spinner=False)
def variant_table(tickers: tuple, tv: float, capital: float, broker_key: str, _broker):
    rows = []
    for name, n, f, ed in VARIANTS:
        sim = PE.simulate(data, tv, n_picks=n, freq=f, expo_daily=ed)
        stt = PE.stats(sim["net"])
        if not stt:
            continue
        n_pos = n or max(PE.MIN_PICKS, round(len(data) * PE.TOP_FRAC))
        avg_trade = capital * float(sim["exposure"].mean()) / n_pos
        ac = Fe.annual_cost_trades(_broker, sim["trades_per_year"], max(avg_trade, 1.0), mkt)
        if ac is None:
            continue
        cpct = ac["total"] / capital
        net_after = sim["net"] - cpct / 252
        rows.append(dict(Παραλλαγή=name, **{"Συναλλαγές/έτος": sim["trades_per_year"], "Κόστος/έτος (€)": ac["total"],
                         "Κόστος % ποσού": cpct, "Απόδοση/έτος μετά κόστος": stt["cagr"] - cpct,
                         "Sharpe μετά κόστος": PE.stats(net_after)["sharpe"], "Μέγ. πτώση": stt["max_dd"]},
                         _n=n, _f=f, _ed=ed))
    return pd.DataFrame(rows)


with st.spinner("Σύγκριση παραλλαγών μετά το κόστος…"):
    VT = variant_table(tuple(sorted(data)), tv, capital, platform.key, platform)
if VT.empty:
    st.error(f"Η {platform.name} δεν προσφέρει αυτές τις αγορές. Διάλεξε άλλη πλατφόρμα ή άλλες μετοχές.")
    st.stop()
best_i = int(VT["Sharpe μετά κόστος"].idxmax())
st.subheader(f"⚙️ Ποια παραλλαγή συμφέρει με {capital:,.0f}€ στη {platform.name}")
st.dataframe(VT.drop(columns=["_n", "_f", "_ed"]), hide_index=True, width="stretch", column_config={
    "Συναλλαγές/έτος": st.column_config.NumberColumn(format="%.0f"),
    "Κόστος/έτος (€)": st.column_config.NumberColumn(format="%.2f €"),
    "Κόστος % ποσού": st.column_config.NumberColumn(format="percent"),
    "Απόδοση/έτος μετά κόστος": st.column_config.NumberColumn(format="percent"),
    "Sharpe μετά κόστος": st.column_config.NumberColumn(format="%.2f"),
    "Μέγ. πτώση": st.column_config.NumberColumn(format="percent")})
choice = st.selectbox("Παραλλαγή", list(VT["Παραλλαγή"]), index=best_i,
                      help="Προεπιλογή: η καλύτερη σχέση απόδοσης/ρίσκου ΜΕΤΑ το κόστος, για αυτό το ποσό και την πλατφόρμα.")
row = VT[VT["Παραλλαγή"] == choice].iloc[0]
cfg = dict(n_picks=None if pd.isna(row["_n"]) else int(row["_n"]), freq=row["_f"], expo_daily=bool(row["_ed"]))
if row["Κόστος % ποσού"] > 0.02:
    st.warning(f"Με αυτό το ποσό το κόστος είναι ~{row['Κόστος % ποσού']:.0%} τον χρόνο, που τρώει μεγάλο μέρος της "
               "αναμενόμενης απόδοσης. Λύσεις: μεγαλύτερο ποσό, πλατφόρμα χωρίς ελάχιστη χρέωση, ή λιγότερες συναλλαγές "
               "(π.χ. ένα ευρύ ETF που αγοράζεις μία φορά – 1 συναλλαγή).")
st.caption("Τα νούμερα του πίνακα υπολογίζονται στο ιστορικό αυτών των μετοχών (μεροληψία επιβίωσης → αισιόδοξα). "
           "Χρησιμεύουν κυρίως για τη σύγκριση των παραλλαγών μεταξύ τους.")
cp = PE.current_portfolio(data, capital, tv, px_eur, **cfg)

# ------------------------------ σημερινή πρόταση ------------------------------
st.subheader("Σήμερα")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Σε μετοχές", f"{cp['exposure']:.0%}", f"{capital * cp['exposure']:,.2f} €", delta_color="off", delta_arrow="off")
m2.metric("Μετρητά", f"{cp['cash']:,.2f} €")
m3.metric("Μετοχές", len(cp["picks"]), f"από {cp['n_universe']}", delta_color="off", delta_arrow="off")
m4.metric("Αγορά", "🟢 ανοδική" if cp["market_ok"] else "🔴 πτωτική", help="Πτωτική = ο δείκτης ίσων βαρών των μετοχών είναι κάτω από τον μέσο όρο 200 ημερών")
if cp["exposure"] < 0.35:
    st.info("Η έκθεση είναι χαμηλή επειδή η μεταβλητότητα των μετοχών είναι υψηλή ή η αγορά πέφτει. "
            "Οι κανόνες αυξάνουν την έκθεση όταν ηρεμήσει η αγορά.")

P = pd.DataFrame([{"Μετοχή": r["ticker"], "Χρηματιστήριο": exchange_of(r["ticker"]).country,
                   "Ποσό (€)": r["amount"], "Βάρος": r["weight"], "Ορμή 12μ": r["momentum"],
                   "Τιμή (€)": r["price_eur"], "Τεμάχια": r["shares"]} for r in cp["picks"]])
st.dataframe(P, hide_index=True, width="stretch", column_config={
    "Ποσό (€)": st.column_config.NumberColumn(format="%.2f €"), "Βάρος": st.column_config.NumberColumn(format="percent"),
    "Ορμή 12μ": st.column_config.NumberColumn(format="percent"), "Τιμή (€)": st.column_config.NumberColumn(format="%.2f €"),
    "Τεμάχια": st.column_config.NumberColumn(format="%.4f", help="Δεκαδικά = κλασματικές μετοχές (χρειάζεται πλατφόρμα που τις υποστηρίζει)")})
whole_needed = [r["ticker"] for r in cp["picks"] if r["shares"] is not None and r["shares"] < 1]
if whole_needed:
    st.warning(f"Με αυτό το ποσό, {len(whole_needed)} μετοχές χρειάζονται **κλασματική αγορά** (λιγότερο από 1 τεμάχιο). "
               "Αυτό γίνεται μόνο σε πλατφόρμες που υποστηρίζουν κλασματικές μετοχές.")
st.caption(f"Επόμενη αναδιάρθρωση: τέλος μήνα ({cp['next_rebalance']}). Η συνολική έκθεση μπορεί να αλλάξει νωρίτερα αν αλλάξει πολύ το ρίσκο.")

sim = cp["sim"]
# ------------------------------ ιστορικό ------------------------------
st.subheader("📈 Πώς θα είχε πάει (με αυτές τις μετοχές)")
s_net, s_b = PE.stats(sim["net"]), PE.stats(sim["bench"])
if s_net:
    b1, b2, b3 = st.columns(3)
    b1.metric("Απόδοση/έτος", f"{s_net['cagr']:+.1%}", f"ίσα βάρη {s_b['cagr']:+.1%}", delta_color="off", delta_arrow="off")
    b2.metric("Μέγ. πτώση", f"{s_net['max_dd']:.0%}", f"ίσα βάρη {s_b['max_dd']:.0%}", delta_color="off", delta_arrow="off")
    b3.metric("Sharpe", f"{s_net['sharpe']:.2f}", f"ίσα βάρη {s_b['sharpe']:.2f}", delta_color="off", delta_arrow="off")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sim["net"].index, y=(1 + sim["net"]).cumprod(), name="Κανόνες", line=dict(color="#1a9850")))
    fig.add_trace(go.Scatter(x=sim["bench"].index, y=(1 + sim["bench"]).cumprod(), name="Ίσα βάρη σε όλες", line=dict(color="#888")))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")
    st.caption("⚠️ Αυτό το ιστορικό χρησιμοποιεί τις **σημερινές** μεγαλύτερες μετοχές, που εξ ορισμού πήγαν καλά "
               "(μεροληψία επιβίωσης), άρα είναι υπεραισιόδοξο. Για την αξιοπιστία των κανόνων, δες τον πίνακα στην αρχή.")

# ------------------------------ εικονικό χαρτοφυλάκιο ------------------------------
st.subheader("🎮 Εικονικό χαρτοφυλάκιο: ξεκίνα χωρίς ρίσκο")
paper = db.get_setting(user["id"], "paper_portfolio", None)
if paper:
    pp = json.loads(paper)
    start = pd.Timestamp(pp["start"])

    @st.cache_data(ttl=3600, show_spinner=False)
    def paper_sim(tickers: tuple, tv: float, cfg: tuple):
        n, f, ed = cfg
        return PE.simulate(K.fetch_many(list(tickers), "5y"), tv, n_picks=n, freq=f, expo_daily=ed)
    _c = pp.get("cfg", {})
    ps = paper_sim(tuple(pp["tickers"]), pp["tv"], (_c.get("n_picks"), _c.get("freq", "M"), _c.get("expo_daily", True)))
    net = ps["net"][ps["net"].index > start]
    value = pp["capital"] * (1 + net).cumprod()
    bench = pp["capital"] * (1 + ps["bench"][ps["bench"].index > start]).cumprod()
    v = float(value.iloc[-1]) if len(value) else pp["capital"]
    p1, p2, p3 = st.columns(3)
    p1.metric("Αξία σήμερα", f"{v:,.2f} €", f"{v / pp['capital'] - 1:+.2%}")
    p2.metric("Ίσα βάρη (σύγκριση)", f"{float(bench.iloc[-1]) if len(bench) else pp['capital']:,.2f} €")
    p3.metric("Από", f"{start:%d/%m/%Y}", f"{len(value)} ημέρες συναλλαγών", delta_color="off", delta_arrow="off")
    if len(value) > 1:
        st.line_chart(pd.DataFrame({"Εικονικό χαρτοφυλάκιο": value, "Ίσα βάρη": bench}), height=220)
    else:
        st.caption("Η παρακολούθηση ξεκινά από την επόμενη ημέρα συναλλαγών.")
    if st.button("Διακοπή εικονικού χαρτοφυλακίου"):
        db.set_setting(user["id"], "paper_portfolio", None)
        st.rerun()
else:
    st.markdown("Ξεκίνα με **εικονικά χρήματα** ακολουθώντας τους κανόνες από σήμερα, και δες πώς πάει πριν βάλεις "
                "πραγματικά. Θα λαμβάνεις και ειδοποιήσεις για τις μηνιαίες αλλαγές (αν τις έχεις ενεργοποιήσει).")
    if st.button(f"Ξεκίνα εικονικά με {capital:,.0f} €", type="primary", icon=":material/play_arrow:"):
        db.set_setting(user["id"], "paper_portfolio", json.dumps(
            {"start": str(date.today()), "capital": capital, "tv": tv, "tickers": sorted(data), "cfg": cfg,
             "platform": platform.key}))
        st.rerun()
