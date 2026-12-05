"""Εργαλεία: μετατροπέας, υπολογιστές, σύγκριση μετοχών, ιστορικά δεδομένα."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import uistate

import analysis as A
import fees as Fe
import market as M
import technicals as TA
from prefs import broker_for_user

user = st.session_state.user
st.title("🧰 Εργαλεία")

CCY = ["EUR", "USD", "GBP", "CHF", "JPY", "SEK", "DKK", "NOK", "PLN", "CZK", "HUF", "RON", "TRY", "CAD", "AUD", "CNY"]
tabs = st.tabs(["💱 Νομίσματα", "🧮 Κέρδος/ζημιά", "📐 Fibonacci", "📍 Pivot points", "🐷 Αποταμίευση",
                "⚖️ Σύγκριση", "🗂️ Ιστορικά δεδομένα"])


@st.cache_data(ttl=60, show_spinner=False)          # ισοτιμίες: ανανέωση κάθε λεπτό
def fx_hist(b, q):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return M.fx_rate(b, q, "1y"), datetime.now(ZoneInfo("Europe/Athens"))


@st.cache_data(ttl=3600, show_spinner=False)         # η ΕΚΤ αλλάζει μία φορά τη μέρα
def ecb_rates():
    import ecb
    return ecb.fetch()


@st.cache_data(ttl=900, show_spinner=False)
def prices(tickers: tuple, period: str):
    return M.download(list(tickers), period)


@st.cache_data(ttl=900, show_spinner=False)
def one(ticker: str):
    return A.get_data(ticker, "max")[0]


def num(x, d=2):
    return f"{x:,.{d}f}"


# ------------------------------ 1. νομίσματα ------------------------------
uistate.bind("tools", {"fx_amt": (100.0, None), "fx_b": (CCY[0], CCY), "fx_q": (CCY[1], CCY),
                       "pl_mk": ("us", list(Fe.MARKETS)), "sv_init": (200.0, None), "sv_mon": (100.0, None),
                       "sv_rate": (7.0, None), "sv_yrs": (20, None), "sv_goal": (100_000.0, None),
                       "cmp": (["AAPL", "MSFT", "^GSPC"], None), "cmp_per": ("1y", ["6mo", "1y", "3y", "5y", "10y"]),
                       "hist_t": ("AAPL", None), "hist_f": ("Ημέρα", ["Ημέρα", "Εβδομάδα", "Μήνας"]),
                       "hist_p": ("1 έτος", ["1 έτος", "5 έτη", "10 έτη", "Όλα"])})
with tabs[0]:
    c1, c2, c3, c4 = st.columns([2, 1.2, 0.4, 1.2])
    amt = c1.number_input("Ποσό", min_value=0.0, step=10.0, key="fx_amt")
    b = c2.selectbox("Από", CCY, key="fx_b")
    c3.markdown("<div style='text-align:center;padding-top:2rem'>→</div>", unsafe_allow_html=True)
    q = c4.selectbox("Σε", CCY, key="fx_q")
    import ecb
    h, fx_at = fx_hist(b, q)
    ecb_day, ecb_all = ecb_rates()
    official = ecb.cross(ecb_all, b, q)
    live = None if h is None or h.empty else float(h.Close.iloc[-1])
    verdict, diff = ecb.check(live, official)
    if b == q:
        rate, src = 1.0, "ίδιο νόμισμα"
    elif verdict == "ok":
        rate, src = live, f"τιμή αγοράς (Yahoo Finance) · ανάγνωση {fx_at:%H:%M:%S} · ✅ ελέγχθηκε με την ΕΚΤ"
    elif verdict == "suspect":
        rate, src = official, f"επίσημη ισοτιμία ΕΚΤ {ecb_day}"
        st.error(f"⚠️ Η τιμή της αγοράς ({live:,.4f}) διαφέρει {diff:+.1%} από την επίσημη της ΕΚΤ — "
                 "πιθανό λάθος της πηγής. Δείχνουμε την επίσημη τιμή της ΕΚΤ μέχρι να διορθωθεί.")
    elif live is not None:
        rate, src = live, f"τιμή αγοράς (Yahoo Finance) · ανάγνωση {fx_at:%H:%M:%S} · η ΕΚΤ δεν απάντησε για έλεγχο"
    elif official is not None:
        rate, src = official, f"επίσημη ισοτιμία ΕΚΤ {ecb_day} (η ζωντανή τιμή δεν είναι διαθέσιμη τώρα)"
    else:
        rate = None
    if rate is None:
        st.warning("Δεν βρέθηκε ισοτιμία αυτή τη στιγμή από καμία πηγή — δοκίμασε σε λίγο. Δεν δείχνουμε αριθμό "
                   "που δεν μπορούμε να επιβεβαιώσουμε.")
    else:
        st.metric(f"{num(amt)} {b} =", f"{num(amt * rate)} {q}", f"1 {b} = {rate:,.4f} {q}", delta_color="off",
                  delta_arrow="off")
        st.caption(f"Πηγή: {src}. Ανανεώνεται κάθε λεπτό. Η τράπεζα/πλατφόρμα σου χρεώνει λίγο χειρότερη "
                   "ισοτιμία (spread, π.χ. Trading 212 +0,15%).")
        if official is not None and b != q:
            st.caption(f"🏛️ Επίσημη ισοτιμία αναφοράς ΕΚΤ ({ecb_day}): 1 {b} = {official:,.4f} {q}")
    if h is not None and not h.empty and verdict != "suspect":
        w = h.tail(5)
        r1, r2, r3 = st.columns(3)
        r1.metric("Εύρος 7 ημερών", f"{w.Low.min():,.4f} – {w.High.max():,.4f}")
        r2.metric("Εύρος 52 εβδομάδων", f"{h.Low.min():,.4f} – {h.High.max():,.4f}")
        r3.metric("Μεταβολή 1 έτους", f"{live / float(h.Close.iloc[0]) - 1:+.2%}")
        st.line_chart(h.Close.rename(f"{b}/{q}"), height=220)

# ------------------------------ 2. κέρδος / ζημιά ------------------------------
with tabs[1]:
    st.caption("Πόσα βγάζεις ή χάνεις σε μια αγοραπωλησία, **μετά τις προμήθειες** της πλατφόρμας σου.")
    names = [x.name for x in Fe.BROKERS]
    mine = broker_for_user(user["id"])
    k1, k2, k3 = st.columns(3)
    br = Fe.BROKERS[names.index(k1.selectbox("Πλατφόρμα", names, index=names.index(mine.name)
                                             if mine is not None and mine.name in names else names.index("Trading 212")))]
    mk = k2.selectbox("Αγορά", list(Fe.MARKETS), format_func=Fe.MARKETS.get, key="pl_mk")
    qty = k3.number_input("Ποσότητα (μετοχές, μπορεί και κλάσμα)", min_value=0.0, value=10.0, step=1.0)
    k4, k5 = st.columns(2)
    buy = k4.number_input("Τιμή αγοράς (€)", min_value=0.0, value=100.0, step=1.0)
    sell = k5.number_input("Τιμή πώλησης (€)", min_value=0.0, value=110.0, step=1.0)
    if qty > 0 and buy > 0:
        cb = Fe.trade_cost(br, mk, qty * buy, "buy", buy)
        cs = Fe.trade_cost(br, mk, qty * sell, "sell", sell) if sell > 0 else {"total": 0.0}
        if cb is None:
            st.warning(f"Η {br.name} δεν προσφέρει αυτή την αγορά.")
        else:
            gross = qty * (sell - buy)
            fee = cb["total"] + cs["total"]
            net = gross - fee
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Επένδυση", f"{qty * buy:,.2f} €")
            m2.metric("Μικτό αποτέλεσμα", f"{gross:+,.2f} €", f"{gross / (qty * buy):+.2%}")
            m3.metric("Προμήθειες (αγορά + πώληση)", f"{fee:,.2f} €", f"{fee / (qty * buy):.2%} του ποσού",
                      delta_color="off", delta_arrow="off")
            m4.metric("Καθαρό αποτέλεσμα", f"{net:+,.2f} €", f"{net / (qty * buy):+.2%}")
            be = (qty * buy + fee) / qty
            st.info(f"**Νεκρό σημείο:** η τιμή πρέπει να φτάσει **{be:,.2f} €** ({be / buy - 1:+.2%}) για να μη χάσεις "
                    "τίποτα μετά τις προμήθειες.")
            st.caption("Δεν περιλαμβάνονται φόροι (μερίσματα, υπεραξία). Για τη φορολογία σου ρώτα λογιστή.")

# ------------------------------ 3. Fibonacci ------------------------------
with tabs[2]:
    st.caption("Επίπεδα όπου πολλοί αναλυτές περιμένουν στήριξη/αντίσταση μετά από μια κίνηση. "
               "⚠️ Στους ελέγχους μας ο Fibonacci **δεν** έδειξε προβλεπτική αξία – χρησιμοποίησέ το ως αναφορά.")
    f0 = st.text_input("Συμπλήρωση από μετοχή (προαιρετικά, υψηλό/χαμηλό 52 εβδομάδων)", key="fib_t",
                       placeholder="π.χ. AAPL")
    hi0, lo0 = 120.0, 100.0
    if f0.strip():
        try:
            dd = one(f0.strip().upper()).tail(252)
            hi0, lo0 = float(dd.High.max()), float(dd.Low.min())
        except Exception as e:
            st.warning(f"Δεν βρέθηκε: {e}")
    f1, f2, f3 = st.columns(3)
    hi = f1.number_input("Υψηλό", value=hi0, format="%.4f", key=f"fib_hi_{hi0}")
    lo = f2.number_input("Χαμηλό", value=lo0, format="%.4f", key=f"fib_lo_{lo0}")
    upt = f3.radio("Κίνηση", ["Άνοδος (χαμηλό→υψηλό)", "Πτώση (υψηλό→χαμηλό)"]).startswith("Άνοδος")
    if hi > lo:
        fb = TA.fibonacci(hi, lo, upt)
        st.dataframe(fb.style.format({"Τιμή": "{:,.4f}"}), hide_index=True, width="stretch")
    else:
        st.error("Το υψηλό πρέπει να είναι μεγαλύτερο από το χαμηλό.")

# ------------------------------ 4. pivot ------------------------------
with tabs[3]:
    st.caption("Σημεία pivot σε 5 συστήματα από το υψηλό, χαμηλό, κλείσιμο (και άνοιγμα) της προηγούμενης περιόδου.")
    p0 = st.text_input("Συμπλήρωση από μετοχή (προαιρετικά, τελευταία ολοκληρωμένη ημέρα)", key="piv_t",
                       placeholder="π.χ. MSFT")
    H0, L0, C0, O0 = 110.0, 100.0, 105.0, 102.0
    if p0.strip():
        try:
            r = one(p0.strip().upper()).iloc[-1]
            H0, L0, C0, O0 = float(r.High), float(r.Low), float(r.Close), float(r.Open)
        except Exception as e:
            st.warning(f"Δεν βρέθηκε: {e}")
    g1, g2, g3, g4 = st.columns(4)
    H = g1.number_input("Υψηλό", value=H0, format="%.4f", key=f"pv_h{H0}")
    L = g2.number_input("Χαμηλό", value=L0, format="%.4f", key=f"pv_l{L0}")
    C = g3.number_input("Κλείσιμο", value=C0, format="%.4f", key=f"pv_c{C0}")
    O = g4.number_input("Άνοιγμα", value=O0, format="%.4f", key=f"pv_o{O0}")
    if H >= L:
        st.dataframe(TA.pivot_levels(H, L, C, O).style.format("{:,.4f}", na_rep="–"), width="stretch")

# ------------------------------ 5. αποταμίευση ------------------------------
with tabs[4]:
    st.caption("Πόσα μπορεί να γίνουν τα χρήματά σου με τακτικές καταθέσεις και ανατοκισμό.")
    s1, s2, s3, s4 = st.columns(4)
    init = s1.number_input("Αρχικό ποσό (€)", min_value=0.0, step=50.0, key="sv_init")
    mon = s2.number_input("Κάθε μήνα (€)", min_value=0.0, step=10.0, key="sv_mon")
    rate = s3.slider("Μέση απόδοση/έτος", 0.0, 15.0, step=0.5, format="%.1f%%", key="sv_rate",
                     help="Οι παγκόσμιες μετοχές ιστορικά ~6–9%/έτος μακροπρόθεσμα, με μεγάλες διακυμάνσεις.") / 100
    yrs = s4.slider("Χρόνια", 1, 50, key="sv_yrs")
    m = np.arange(yrs * 12 + 1)
    r_m = (1 + rate) ** (1 / 12) - 1
    val = init * (1 + r_m) ** m + (mon * (((1 + r_m) ** m - 1) / r_m) if r_m > 0 else mon * m)
    paid = init + mon * m
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=m / 12, y=paid, name="Καταθέσεις", line=dict(color="#999")))
    fig.add_trace(go.Scatter(x=m / 12, y=val, name="Αξία", fill="tonexty", line=dict(color="#1a9850")))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Χρόνια", yaxis_title="€",
                      legend=dict(orientation="h", y=1.1))
    v1, v2, v3 = st.columns(3)
    v1.metric("Τελική αξία", f"{val[-1]:,.0f} €")
    v2.metric("Κατέθεσες", f"{paid[-1]:,.0f} €")
    v3.metric("Κέρδος από ανατοκισμό", f"{val[-1] - paid[-1]:,.0f} €")
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    goal = st.number_input("Στόχος (€)", min_value=0.0, step=10_000.0, key="sv_goal")
    hit = np.argmax(val >= goal) if (val >= goal).any() else None
    st.info(f"Τον στόχο των {goal:,.0f} € τον φτάνεις σε **{hit / 12:.1f} χρόνια**." if hit else
            f"Σε {yrs} χρόνια δεν φτάνεις τα {goal:,.0f} €: αύξησε τη μηνιαία κατάθεση ή τα χρόνια.")
    st.caption("Υπολογισμός με σταθερή απόδοση. Στην πράξη υπάρχουν χρονιές με πτώσεις −20% έως −40%.")

# ------------------------------ 6. σύγκριση ------------------------------
with tabs[5]:
    st.caption("Σύγκρινε έως 6 μετοχές, δείκτες, ETF ή κρύπτο: απόδοση, ρίσκο και πόσο κινούνται μαζί.")
    base_cmp = ["AAPL", "MSFT", "NVDA", "VWCE.DE", "^GSPC", "BTC-EUR", "GC=F"]
    st.session_state["cmp"] = list(st.session_state.get("cmp") or [])[:6]
    cmp = st.multiselect("Σύμβολα", base_cmp + [x for x in st.session_state["cmp"] if x not in base_cmp],
                         max_selections=6, accept_new_options=True, key="cmp")
    per = st.segmented_control("Περίοδος", ["6mo", "1y", "3y", "5y", "10y"], key="cmp_per",
                               format_func={"6mo": "6 μήνες", "1y": "1 έτος", "3y": "3 έτη", "5y": "5 έτη",
                                            "10y": "10 έτη"}.get) or "1y"
    if len(cmp) >= 1:
        dd = prices(tuple(s.strip().upper() for s in cmp), per)
        if dd:
            Cl = pd.DataFrame({k: v.Close for k, v in dd.items()})
            Cl = Cl[Cl.index.dayofweek < 5].ffill().dropna(how="all")
            norm = Cl / Cl.bfill().iloc[0] * 100
            fig = go.Figure([go.Scatter(x=norm.index, y=norm[c], name=c) for c in norm])
            fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Αξία 100 στην αρχή",
                              hovermode="x unified", legend=dict(orientation="h", y=1.08))
            st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
            R = Cl.pct_change(fill_method=None)
            rows = []
            for c in Cl:
                x = R[c].dropna()
                eq = (1 + x).cumprod()
                rows.append({"Σύμβολο": c, "Απόδοση": float(eq.iloc[-1] - 1) if len(eq) else np.nan,
                             "Μεταβλητότητα/έτος": float(x.std() * np.sqrt(252)),
                             "Μέγ. πτώση": float((eq / eq.cummax() - 1).min()) if len(eq) else np.nan,
                             "Sharpe (χωρίς επιτόκιο)": float(np.sqrt(252) * x.mean() / x.std()) if x.std() > 0 else np.nan})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                         column_config={k: st.column_config.NumberColumn(format="percent")
                                        for k in ["Απόδοση", "Μεταβλητότητα/έτος", "Μέγ. πτώση"]} |
                         {"Sharpe (χωρίς επιτόκιο)": st.column_config.NumberColumn(format="%.2f")})
            if len(Cl.columns) > 1:
                corr = R.corr()
                hm = go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.index, zmin=-1, zmax=1,
                                          colorscale="RdBu", text=corr.round(2).values, texttemplate="%{text}"))
                hm.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), title="Συσχέτιση ημερήσιων κινήσεων")
                st.plotly_chart(hm, width="stretch", config={"displaylogo": False})
                st.caption("Κοντά στο 1 = κινούνται μαζί (λίγη διασπορά) · κοντά στο 0 = ανεξάρτητα · αρνητικό = αντίθετα.")
        else:
            st.warning("Δεν βρέθηκαν δεδομένα.")

# ------------------------------ 7. ιστορικά δεδομένα ------------------------------
with tabs[6]:
    h1, h2, h3 = st.columns([2, 1, 1])
    ht = h1.text_input("Σύμβολο", key="hist_t").strip().upper()
    hf = h2.selectbox("Συχνότητα", ["Ημέρα", "Εβδομάδα", "Μήνας"], key="hist_f")
    hp = h3.selectbox("Περίοδος", ["1 έτος", "5 έτη", "10 έτη", "Όλα"], key="hist_p")
    if ht:
        try:
            d = one(ht)[["Open", "High", "Low", "Close", "Volume"]]
            if hf != "Ημέρα":
                d = TA.resample(d, "W" if hf == "Εβδομάδα" else "ME")
            if hp != "Όλα":
                d = d[d.index >= d.index[-1] - pd.DateOffset(years=int(hp.split()[0]))]
            out = d.sort_index(ascending=False).rename(columns={"Open": "Άνοιγμα", "High": "Υψηλό", "Low": "Χαμηλό",
                                                                "Close": "Κλείσιμο", "Volume": "Όγκος"})
            out.insert(4, "Μεταβολή %", out["Κλείσιμο"] / out["Κλείσιμο"].shift(-1) - 1)
            st.dataframe(out, width="stretch", height=380,
                         column_config={"Μεταβολή %": st.column_config.NumberColumn(format="percent"),
                                        "_index": st.column_config.DateColumn("Ημερομηνία", format="DD/MM/YYYY")})
            st.download_button("⬇️ Λήψη CSV", out.to_csv(date_format="%Y-%m-%d").encode("utf-8-sig"),
                               file_name=f"{ht}_{hf}.csv", mime="text/csv")
            st.caption("Τιμές προσαρμοσμένες για μερίσματα και διασπάσεις (Yahoo Finance).")
        except Exception as e:
            st.warning(f"Δεν βρέθηκαν δεδομένα για {ht}: {e}")

uistate.persist("tools")
