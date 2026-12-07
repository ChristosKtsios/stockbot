from datetime import date

import streamlit as st

import analysis as A
import db
import crypto as CR
from exchanges import CRYPTO, EXCHANGES, exchange_of, label
import forecast as F
import fundamentals as FU
import legal
import market as M
import pandas as pd
import plotly.graph_objects as go
import drawchart
import plotting as PL
import technicals as TA
import glossary
import mode
import uistate
from prefs import cost_line

user = st.session_state.user
ALL = "🌍 Όλα τα χρηματιστήρια"


@st.cache_data(ttl=60, show_spinner=False)
def load(ticker, period):
    return A.get_data(ticker, period)


@st.cache_data(ttl=900, show_spinner=False)
def run_forecast(ticker, period, target_vol):
    df, _ = load(ticker, period)
    return F.forecast(df, target_vol), F.backtest_exposure(df, target_vol), F.reliability(df)


@st.cache_data(ttl=60, show_spinner=False)
def intraday_data(ticker, label):
    return M.intraday(ticker, label)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def stats(ticker, _df):
    return M.key_stats(ticker, _df)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def financials_c(ticker, quarterly):
    return FU.financials(ticker, quarterly)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def analysts_c(ticker):
    return FU.analysts(ticker)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def etf_c(ticker):
    return FU.etf_info(ticker)


@st.cache_data(ttl=1800, show_spinner=False)
@st.cache_data(ttl=6 * 3600, show_spinner=False)
def earnings(t):
    return A.next_earnings(t)


@st.cache_data(ttl=3600, show_spinner=False)
def search(q):
    """Yahoo + ελληνικά ονόματα του ΧΑ (π.χ. «Πειραιώς», «ΔΕΗ», greeklish)."""
    import athex as X
    try:
        gr = [(s, n, "ATH") for s, n in X.search(q, None, db.get_athex_names(), limit=8)]
    except Exception:
        gr = []
    seen = {s for s, _, _ in gr}
    return gr + [r for r in A.search_ticker(q, max_results=20) if r[0] not in seen]


def looks_like_symbol(q: str) -> bool:
    return q.isupper() or "." in q or any(ch.isdigit() for ch in q)


def _today():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Europe/Athens")).date()


st.title("📊 Ανάλυση μετοχής")
SIMPLE = mode.is_simple()

# ------------------------- επιλογή μετοχής -------------------------
c1, c2 = st.columns([2, 3])
_EX = EXCHANGES + [CRYPTO]
ex_labels = [ALL] + [label(e) for e in _EX]
uistate.bind("analyze", {"ex_choice": (ALL, ex_labels)})
if SIMPLE:                                   # απλή προβολή: μόνο το πεδίο αναζήτησης
    c2 = st.container()
    ex_choice = ALL
else:
    ex_choice = c1.selectbox("Χρηματιστήριο", ex_labels, key="ex_choice",
                             help="Διάλεξε αγορά για να φιλτράρεις την αναζήτηση, ή άφησε «Όλα». "
                                  "Κρυπτονομίσματα: γράψε π.χ. BTC ή ETH (τιμή σε €).")
ex = None if ex_choice == ALL else _EX[ex_labels.index(ex_choice) - 1]

if "open_ticker" in st.session_state:                      # ήρθε από άλλη σελίδα (Αγορές, Προτάσεις…)
    st.session_state["q_input"] = st.session_state.pop("open_ticker")
uistate.bind("analyze", {"q_input": ("", None)})             # θυμάται το τελευταίο σύμβολο
q = c2.text_input("Εταιρεία ή σύμβολο", key="q_input",
                  placeholder=f"π.χ. {ex.example if ex else 'OPAP.AT, Apple, Siemens'}")

ticker = None
if q.strip():
    q = q.strip()
    if ex is CRYPTO or q.upper() in CR.TESTED or q.upper() in CR.UNTESTED:
        ticker = q.upper() if CR.is_crypto(q.upper()) else q.upper() + "-EUR"
    elif looks_like_symbol(q):
        ticker = q.upper()
        if ex and ex.suffix and "." not in ticker:
            ticker += ex.suffix
    else:
        results = search(q)
        if ex:
            results = [r for r in results if (exchange_of(r[0]).suffix == ex.suffix)
                       and (ex.suffix or "." not in r[0])]
        if not results:
            st.warning("Δεν βρέθηκαν αποτελέσματα. Δοκίμασε άλλο όνομα ή γράψε το σύμβολο.")
        else:
            opts = {f"{s} – {n}  ·  {exchange_of(s).country}": s for s, n, _ in results}
            ticker = opts[st.selectbox(f"Αποτελέσματα ({len(opts)})", list(opts))]


# ------------------------- σχέδια χρήστη (ελεύθερα + με κουμπιά) -------------------------
DRAW_KINDS = ["Οριζόντιο επίπεδο", "Γραμμή τάσης", "Ζώνη τιμών", "Σημείωση"]


def _describe(s: dict) -> str:
    lab = (s.get("label") or {}).get("text") or ""
    t = s.get("type")
    if t == "line" and s.get("xref") == "paper":
        d = f"Επίπεδο {float(s['y0']):,.2f}"
    elif t == "line":
        d = f"Γραμμή {str(s.get('x0'))[:10]} → {str(s.get('x1'))[:10]}"
    elif t == "rect" and s.get("xref") == "paper":
        d = f"Ζώνη {min(float(s['y0']), float(s['y1'])):,.2f} – {max(float(s['y0']), float(s['y1'])):,.2f}"
    elif t == "rect":
        d = "Ορθογώνιο"
    elif t == "circle":
        d = "Κύκλος"
    elif t == "path":
        d = "Ελεύθερο σχέδιο"
    else:
        d = t or "Σχήμα"
    if s.get("yref") not in (None, "y"):
        d += " (κάτω πάνελ)"
    return d + (f" · «{lab}»" if lab else "")


def _log_notes(notes, to_log: bool):
    """Στη λογαριθμική κλίμακα οι σημειώσεις του Plotly θέλουν log10(τιμή)· σώζουμε πάντα την πραγματική τιμή."""
    import math
    out = []
    for n in notes:
        n = dict(n)
        if n.get("yref", "y") == "y" and isinstance(n.get("y"), (int, float)):
            n["y"] = (math.log10(n["y"]) if n["y"] > 0 else n["y"]) if to_log else 10 ** n["y"]
        out.append(n)
    return out


def draw_panel(fig, ticker, cdf, interval, log):
    uid = user["id"]
    d = db.get_drawings(uid, ticker)
    # Πρώτα σώζουμε ό,τι άλλαξε ο χρήστης στο διάγραμμα (η τιμή του component υπάρχει ήδη στο session_state),
    # ώστε το διάγραμμα που στέλνουμε πίσω να έχει τα νέα σχέδια και όχι τα παλιά.
    val = st.session_state.get(f"dc_{ticker}")
    sk = f"_dc_seq_{ticker}"
    if val and val.get("seq") and val["seq"] != st.session_state.get(sk):     # νέα αλλαγή από το διάγραμμα
        st.session_state[sk] = val["seq"]
        new = {"shapes": val.get("shapes", []), "notes": _log_notes(val.get("notes", []), False) if log
               else val.get("notes", [])}
        if not drawchart.same(new, d):
            try:
                db.save_drawings(uid, ticker, new)
                d = new
                st.toast("Τα σχέδια αποθηκεύτηκαν", icon="💾")
            except ValueError as e:
                st.error(str(e))
    shown = {"shapes": d.get("shapes", []), "notes": _log_notes(d.get("notes", []), True) if log else d.get("notes", [])}
    drawchart.apply(fig, shown)
    _tf = {"5 λεπτά": "5m", "15 λεπτά": "15m", "1 ώρα": "1h", "Ημέρα": "1D", "Εβδομάδα": "1W", "Μήνας": "1M"}
    drawchart.chart(fig, key=f"dc_{ticker}", config=dict(PL.CHART_CONFIG, displayModeBar=False),
                    uirevision=f"{ticker}|{interval}|{log}", title=f"{ticker}, {_tf.get(interval, interval)}")

    n_all = len(d.get("shapes", [])) + len(d.get("notes", []))
    with st.expander(f"✏️ Σχέδια με κουμπιά ({n_all} αποθηκευμένα)", expanded=False):
        st.caption("Δύο τρόποι: **ελεύθερα** με τα εργαλεία πάνω δεξιά στο διάγραμμα (γραμμή, ελεύθερο χέρι, "
                   "ορθογώνιο, κύκλος, σβήσιμο) ή **με ακρίβεια** εδώ, γράφοντας τιμές. Όλα σώζονται αυτόματα.")
        last_close = float(cdf["Close"].iloc[-1])
        idx = cdf.index
        d_end = pd.Timestamp(idx[-1]).date()
        d_start = pd.Timestamp(idx[max(len(idx) - 60, 0)]).date()
        st.session_state.setdefault("draw_kind", DRAW_KINDS[0])
        what = st.segmented_control("Τι θέλεις να προσθέσεις;", DRAW_KINDS, key="draw_kind") or DRAW_KINDS[0]
        with st.form(f"draw_form_{what}", clear_on_submit=False, border=True):
            c1, c2 = st.columns([3, 1])
            text = c1.text_input("Ετικέτα (προαιρετικά)" if what != "Σημείωση" else "Κείμενο σημείωσης",
                                 max_chars=80)
            color = c2.color_picker("Χρώμα", "#ff7f0e")
            shape = note = None
            if what == "Οριζόντιο επίπεδο":
                price = st.number_input("Τιμή", value=round(last_close, 4), min_value=0.0, format="%.4f")
                dash = st.selectbox("Στυλ", ["Συνεχής", "Διακεκομμένη", "Τελείες"])
                shape = dict(type="line", xref="paper", x0=0, x1=1, yref="y", y0=price, y1=price,
                             line=dict(color=color, width=2,
                                       dash={"Συνεχής": "solid", "Διακεκομμένη": "dash", "Τελείες": "dot"}[dash]))
            elif what == "Γραμμή τάσης":
                a1, a2, a3, a4 = st.columns(4)
                x0 = a1.date_input("Ημ/νία 1", d_start, format="DD/MM/YYYY")
                y0 = a2.number_input("Τιμή 1", value=round(float(cdf["Close"].iloc[max(len(idx) - 60, 0)]), 4),
                                     min_value=0.0, format="%.4f")
                x1 = a3.date_input("Ημ/νία 2", d_end, format="DD/MM/YYYY")
                y1 = a4.number_input("Τιμή 2", value=round(last_close, 4), min_value=0.0, format="%.4f")
                ext = st.checkbox("Προέκταση 30 ημέρες προς τα δεξιά")
                if ext and x1 != x0:
                    days = (x1 - x0).days
                    slope = (y1 - y0) / days
                    x1, y1 = x1 + pd.Timedelta(days=30), y1 + slope * 30
                shape = dict(type="line", xref="x", yref="y", x0=str(x0), y0=y0, x1=str(x1), y1=y1,
                             line=dict(color=color, width=2))
            elif what == "Ζώνη τιμών":
                b1, b2 = st.columns(2)
                lo = b1.number_input("Από τιμή", value=round(last_close * 0.97, 4), min_value=0.0, format="%.4f")
                hi = b2.number_input("Έως τιμή", value=round(last_close * 1.03, 4), min_value=0.0, format="%.4f")
                shape = dict(type="rect", xref="paper", x0=0, x1=1, yref="y", y0=min(lo, hi), y1=max(lo, hi),
                             fillcolor=color, opacity=0.18, line=dict(color=color, width=1), layer="below")
            else:
                b1, b2 = st.columns(2)
                nx = b1.date_input("Ημερομηνία", d_end, format="DD/MM/YYYY")
                ny = b2.number_input("Τιμή", value=round(last_close, 4), min_value=0.0, format="%.4f")
                note = dict(x=str(nx), y=ny, xref="x", yref="y", text=text or "Σημείωση", showarrow=True,
                            arrowhead=2, ax=0, ay=-40, bgcolor="rgba(255,255,255,0.85)", bordercolor=color,
                            font=dict(color=color))
            if shape is not None and text:
                shape["label"] = {"text": text, "textposition": "end" if shape["type"] == "line" else "top left",
                                  "font": {"color": color}}
            if st.form_submit_button("➕ Προσθήκη στο διάγραμμα", type="primary"):
                if what == "Σημείωση" and not text.strip():
                    st.warning("Γράψε κείμενο για τη σημείωση.")
                else:
                    new = {"shapes": d.get("shapes", []) + ([dict(shape, name=drawchart.USER)] if shape else []),
                           "notes": d.get("notes", []) + ([dict(note, name=drawchart.USER)] if note else [])}
                    try:
                        db.save_drawings(uid, ticker, new)
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

        items = [("s", i, _describe(s)) for i, s in enumerate(d.get("shapes", []))] + \
                [("n", i, f"Σημείωση · «{str(n.get('text', ''))[:40]}»") for i, n in enumerate(d.get("notes", []))]
        if items:
            st.markdown("**Τα σχέδιά σου σε αυτό το σύμβολο**")
            labels = {f"{k + 1}. {txt}": (t, i) for k, (t, i, txt) in enumerate(items)}
            pick = st.multiselect("Επίλεξε για διαγραφή", list(labels), key=f"draw_del_{ticker}", placeholder="Διάλεξε σχέδια…")
            c1, c2, c3 = st.columns([2, 2, 3])
            if c1.button("🗑️ Διαγραφή επιλεγμένων", disabled=not pick):
                rm = {labels[p] for p in pick}
                db.save_drawings(uid, ticker, {
                    "shapes": [s for i, s in enumerate(d.get("shapes", [])) if ("s", i) not in rm],
                    "notes": [n for i, n in enumerate(d.get("notes", [])) if ("n", i) not in rm]})
                st.session_state.pop(f"draw_del_{ticker}", None)
                st.rerun()
            sure = c3.checkbox("Ναι, σβήσε όλα τα σχέδια αυτού του συμβόλου", key=f"draw_sure_{ticker}")
            if c2.button("Διαγραφή όλων", disabled=not sure):
                db.save_drawings(uid, ticker, {"shapes": [], "notes": []})
                st.session_state.pop(f"draw_sure_{ticker}", None)
                st.rerun()
        else:
            st.caption("Δεν έχεις σχέδια ακόμα σε αυτό το σύμβολο.")
        vers = db.drawing_versions(uid, ticker)
        if vers:
            st.markdown("**🕘 Προηγούμενες εκδόσεις** (αν σβήσεις κάτι κατά λάθος)")
            from datetime import timezone as _tz
            from zoneinfo import ZoneInfo
            _z = ZoneInfo("Europe/Athens")
            _loc = lambda d: (d if d.tzinfo else d.replace(tzinfo=_tz.utc)).astimezone(_z).strftime("%d/%m/%Y %H:%M")
            vlab = {v["id"]: f"{_loc(v['saved_at'])} · {v['shapes']} σχήματα, {v['notes']} σημειώσεις" for v in vers}
            h1, h2 = st.columns([3, 1])
            pick = h1.selectbox("Έκδοση", list(vlab), format_func=vlab.get, key=f"dv_{ticker}",
                                label_visibility="collapsed")
            if h2.button("↩️ Επαναφορά", key=f"dvr_{ticker}", width="stretch"):
                db.restore_drawing_version(uid, pick)
                st.rerun()

RISK = {"Συντηρητικό (15%)": 0.15, "Μέτριο (20%)": 0.20, "Επιθετικό (25%)": 0.25}

if legal.public_mode():          # δημόσια σελίδα: ίδιο γενικό μοντέλο για όλους, όχι εξατομίκευση
    target_vol = F.DEFAULT_TARGET_VOL
elif SIMPLE:
    uistate.bind("analyze", {"risk": ("Μέτριο (20%)", list(RISK))})
    target_vol = RISK.get(st.session_state.get("risk"), 0.20)
else:
    uistate.bind("analyze", {"risk": ("Μέτριο (20%)", list(RISK))})
    risk_choice = st.segmented_control("Προφίλ ρίσκου", list(RISK), key="risk",
                                       help="Στόχος ετήσιας μεταβλητότητας για το μέγεθος θέσης") or "Μέτριο (20%)"
    target_vol = RISK[risk_choice]
POS_LABEL = "Έκθεση μοντέλου (γενική)" if legal.public_mode() else "Προτεινόμενη θέση"
period = "10y"

if not ticker:
    st.info("Διάλεξε χρηματιστήριο (προαιρετικά) και γράψε όνομα εταιρείας ή σύμβολο.")
    uistate.persist("analyze")
    st.stop()

try:
    with st.spinner(f"Φόρτωση {ticker}…"):
        df, name = load(ticker, period)
        fc, bt, rel = run_forecast(ticker, period, target_vol)
except Exception as e:
    st.error(f"Δεν ήταν δυνατή η φόρτωση του {ticker}: {e}")
    st.stop()

db.log_forecast(ticker, fc)
next_e = earnings(ticker)
last = df.iloc[-1]
chg = df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1
exch = exchange_of(ticker)
lo68, hi68 = fc["range68"]
lo95, hi95 = fc["range95"]
ANN = F.ann_days(df.index)

# ------------------------- κεφαλίδα -------------------------
st.subheader(f"{ticker} – {name}")
st.caption(f"{exch.country} · {exch.name} · τελευταίο ολοκληρωμένο κλείσιμο {fc['date']}")
if fc.get("crypto"):
    st.info("🪙 **Κρυπτονόμισμα:** η θέση ακολουθεί τους κανόνες που ελέγχθηκαν για τα κρύπτο: διπλάσιος στόχος ρίσκου "
            "και **0% όταν η τιμή είναι κάτω από τον μέσο όρο 200 ημερών**. Το εύρος είναι φαρδύτερο (παχιές ουρές). "
            "Προτεινόμενο όριο: έως 5–10% του συνολικού σου χαρτοφυλακίου σε κρύπτο." +
            ("" if CR.tested(ticker) else " ⚠️ Οι κανόνες ελέγχθηκαν μόνο σε **BTC και ETH**: για αυτό το νόμισμα δεν υπάρχει "
                                          "απόδειξη και ο κίνδυνος κατάρρευσης είναι πολύ μεγαλύτερος."))
if (_today() - date.fromisoformat(fc["date"])).days > 7:
    st.warning("⚠️ Τα τελευταία δεδομένα είναι πάνω από μία εβδομάδα παλιά (μετοχή σε αναστολή ή εκτός διαπραγμάτευσης;). "
               "Η πρόγνωση μπορεί να μην ισχύει.")
m1, m2, m3, m4 = st.columns(4)
def _delay_text(t: str) -> str:
    if CR.is_crypto(t) or t.endswith("=X"):
        return "σχεδόν πραγματικός χρόνος"
    if "." not in t and not t.startswith("^"):
        return "πραγματικός χρόνος (ΗΠΑ)"
    return "καθυστέρηση ~15' από το χρηματιστήριο"


@st.fragment(run_every=60)
def live_price():
    """Τελευταία τιμή: ξαναδιαβάζεται κάθε λεπτό χωρίς να φορτώνει ξανά η σελίδα."""
    lp, when, prev = float(last.Close), None, float(df.Close.iloc[-2]) if len(df) > 1 else float(last.Close)
    try:
        d5 = intraday_data(ticker, "5 λεπτά")
        c5 = d5.Close.dropna()
        if len(c5):
            lp, when = float(c5.iloc[-1]), pd.Timestamp(c5.index[-1])
            when = when.tz_convert("Europe/Athens") if when.tzinfo else when
            dc = df.Close.dropna()
            prev = float(dc.iloc[-2]) if dc.index[-1].date() >= when.date() and len(dc) > 1 else float(dc.iloc[-1])
    except Exception:
        pass
    if prev and abs(lp / prev - 1) > 0.5:          # ασυμφωνία πηγών → μένουμε στο ημερήσιο
        lp, when, prev = float(last.Close), None, float(last.Close) / (1 + chg)
    st.metric("Τιμή", f"{lp:,.2f}", f"{lp / prev - 1:+.2%}" if prev else None,
              help="Ανανεώνεται αυτόματα κάθε λεπτό, όσο είναι ανοιχτή η σελίδα.")
    st.caption((f"🕒 {when:%H:%M} · " if when is not None else "") + _delay_text(ticker.upper()))


with m1:
    live_price()
m2.metric(POS_LABEL, f"{fc['exposure']:.0%}", fc["action"], delta_color="off", delta_arrow="off",
          help="Το ποσοστό έκθεσης που βγάζει το μοντέλο στόχευσης ρίσκου (ελεγμένο σε δεδομένα που δεν είχε δει). "
               "Είναι εκτίμηση μοντέλου, ίδια για όλους με το ίδιο προφίλ, όχι προσωπική σύσταση.")
m3.metric("Κίνδυνος πτώσης >10% (20 ημ.)", F.risk_text(fc['drop_risk']), fc["drop_risk_label"], delta_color="off",
          delta_arrow="off", help=glossary.short("Κίνδυνος πτώσης"))
m4.metric("Μεταβλητότητα", f"{fc['vol']:.0%}", "ετησίως", delta_color="off", delta_arrow="off",
          help=glossary.short("Μεταβλητότητα"))
if next_e and (pd_days := (next_e - _today()).days) <= 30:
    st.warning(f"📅 Ανακοίνωση αποτελεσμάτων σε {pd_days} ημέρες ({next_e:%d/%m}). Γύρω από τα αποτελέσματα "
               "οι κινήσεις είναι συχνά μεγαλύτερες από το εύρος της πρόγνωσης.")

legal.show_disclosure(fc["date"])
ks = stats(ticker, df)
qtype = (ks.get("Θεμελιώδη", {}) or {}).get("Τύπος") or ("CRYPTOCURRENCY" if fc.get("crypto") else "EQUITY")
is_fund = qtype in ("ETF", "MUTUALFUND")
names_ = ["📈 Διάγραμμα", "🧭 Τεχνική περίληψη", "🔮 Πρόγνωση & θέση", "🏢 Εταιρεία"]
extra = ["🧺 ETF: σύνθεση & κόστος"] if is_fund else ([] if qtype in ("CRYPTOCURRENCY", "INDEX", "CURRENCY", "FUTURE")
                                                       else ["📑 Οικονομικά", "🎯 Αναλυτές"])
is_gr = ticker.upper().endswith(".AT")
if is_gr:
    extra = extra + ["🇬🇷 Ανακοινώσεις ΧΑ"]
if SIMPLE:
    # απλή προβολή: 4 καρτέλες (+ ανακοινώσεις ΧΑ)· τα υπόλοιπα σε ένα «Περισσότερα» στο τέλος
    adv_titles = [x for x in extra if x != "🇬🇷 Ανακοινώσεις ΧΑ"]
    tabs_ = st.tabs(names_ + (["🇬🇷 Ανακοινώσεις ΧΑ"] if is_gr else []))
    tab_chart, tab_tech, tab_fc, tab_co = tabs_[:4]
    _adv = st.expander("➕ Περισσότερα: " + ", ".join(t.split(" ", 1)[1] for t in adv_titles + ["💬 Κοινότητα"])
                       + " (ή άλλαξε σε «Προχωρημένη» προβολή)")
    tab_extra = []
    for t in adv_titles:
        c = _adv.container(border=True)
        c.markdown(f"##### {t}")
        tab_extra.append(c)
    if is_gr:
        tab_extra.append(tabs_[4])
    tab_comm = _adv.container(border=True)
    tab_comm.markdown("##### 💬 Κοινότητα")
else:
    tabs_ = st.tabs(names_ + extra + ["💬 Κοινότητα"])
    tab_chart, tab_tech, tab_fc, tab_co = tabs_[:4]
    tab_extra, tab_comm = tabs_[4:-1], tabs_[-1]

# ------------------------- διάγραμμα -------------------------
WIN = {"3Μ": 0.25, "6Μ": 0.5, "1Ε": 1, "2Ε": 2, "5Ε": 5, "Όλα": None}
uistate.bind("analyze", {"iv": ("Ημέρα", list(M.INTERVALS)), "kind": (PL.KINDS[0], PL.KINDS), "log": (False, None),
                         "ovl": (["SMA 50", "SMA 200", "Πρόγνωση 20 ημ."], PL.OVERLAYS),
                         "pnl": (["Όγκος", "Προτεινόμενη θέση"], PL.PANELS), "win": ("1Ε", list(WIN)),
                         "tf": ("Ημέρα", None), "fin_per": ("Ετήσια", ["Ετήσια", "Τριμηνιαία"])})
with tab_chart:
    import streamlit.components.v1 as components
    import tvchart
    # όπως στο Capital.gr: Ιστορικό · Intraday · Τεχν. Ανάλυση · Τεχν. Αν. Στατικό · Metastock
    c_hist, c_intra, c_tv, c_static, c_ms, c_draw = st.tabs(
        ["Ιστορικό", "Intraday", "Τεχν. Ανάλυση", "Τεχν. Αν. Στατικό", "Metastock", "✏️ Τα σχέδιά μου (αποθηκεύονται)"],
        default="Τεχν. Ανάλυση")
    with c_tv:
        components.html(tvchart.html(ticker), height=680)
        st.caption("Διάγραμμα TradingView: αριστερά τα εργαλεία σχεδίασης (γραμμές, Fibonacci, κείμενο, μέτρηση…), "
                   "πάνω διάστημα (1D, ώρες), τύπος κεριών, **Indicators** (RSI, Stoch RSI, MACD… — στις ρυθμίσεις "
                   "του RSI αλλάζεις 14 ↔ 7), κάτω εύρος και log. ⚠️ Τα σχέδια δεν αποθηκεύονται όταν κλείσεις τη "
                   "σελίδα· για να σχεδιάσεις και να **κρατηθεί για πάντα**, χρησιμοποίησε την καρτέλα "
                   "«✏️ Τα σχέδιά μου».")
    with c_hist:
        hp = st.segmented_control("Περίοδος", ["1 μήνας", "3 μήνες", "6 μήνες", "1 έτος", "5 έτη", "Όλα"],
                                  default="3 μήνες", key="hist_rng")
        days = {"1 μήνας": 31, "3 μήνες": 92, "6 μήνες": 183, "1 έτος": 366, "5 έτη": 1827}.get(hp)
        h = df if days is None else df[df.index >= df.index[-1] - pd.Timedelta(days=days)]
        ht = pd.DataFrame({"Ημερομηνία": h.index.strftime("%d/%m/%Y"), "Άνοιγμα": h.Open, "Υψηλό": h.High,
                           "Χαμηλό": h.Low, "Κλείσιμο": h.Close, "Μεταβολή %": h.Close.pct_change() * 100,
                           "Όγκος": h.Volume})[::-1]
        st.dataframe(ht.style.format({"Άνοιγμα": "{:,.2f}", "Υψηλό": "{:,.2f}", "Χαμηλό": "{:,.2f}",
                                      "Κλείσιμο": "{:,.2f}", "Μεταβολή %": "{:+.2f}%", "Όγκος": "{:,.0f}"}, na_rep="–")
                     .map(lambda v: f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777'}",
                          subset=["Μεταβολή %"]),
                     hide_index=True, width="stretch", height=420)
        st.download_button("⬇️ Λήψη σε Excel/CSV", ht.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           f"{ticker}_istoriko.csv", "text/csv", key="hist_dl")
    with c_intra:
        try:
            idf = intraday_data(ticker, "5 λεπτά")
        except Exception:
            idf = None
        if idf is None or len(idf) == 0:
            st.info("Δεν υπάρχουν ενδοημερήσια δεδομένα αυτή τη στιγμή.")
        else:
            idx = idf.index.tz_convert("Europe/Athens") if getattr(idf.index, "tz", None) is not None else idf.index
            idf = idf.set_axis(idx.tz_localize(None) if getattr(idx, "tz", None) is not None else idx)
            day = idf[idf.index.date == idf.index[-1].date()]
            prev = float(idf.Close[idf.index.date < idf.index[-1].date()].iloc[-1]) if (idf.index.date < idf.index[-1].date()).any() else float(day.Open.iloc[0])
            chg = float(day.Close.iloc[-1]) / prev - 1
            col = "#1a9850" if chg >= 0 else "#d73027"
            i1, i2, i3, i4 = st.columns(4)
            i1.metric("Τελευταία", f"{day.Close.iloc[-1]:,.2f}", f"{chg:+.2%}")
            i2.metric("Υψηλό ημέρας", f"{day.High.max():,.2f}")
            i3.metric("Χαμηλό ημέρας", f"{day.Low.min():,.2f}")
            i4.metric("Όγκος ημέρας", M.fmt_big(float(day.Volume.sum())))
            fi = go.Figure()
            fi.add_scatter(x=day.index, y=day.Close, mode="lines", line=dict(color=col, width=2), name="Τιμή")
            fi.add_hline(y=prev, line_dash="dot", line_color="#888", annotation_text=f"Προηγ. κλείσιμο {prev:,.2f}")
            fi.add_bar(x=day.index, y=day.Volume, yaxis="y2", marker_color="rgba(120,120,120,0.35)", name="Όγκος")
            lo, hi = float(min(day.Low.min(), prev)), float(max(day.High.max(), prev))
            fi.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, hovermode="x unified",
                             yaxis=dict(range=[lo - (hi - lo) * 0.05, hi + (hi - lo) * 0.05], side="right"),
                             yaxis2=dict(overlaying="y", range=[0, float(day.Volume.max()) * 4], visible=False))
            st.plotly_chart(fi, width="stretch", config={"displaylogo": False})
            st.caption(f"Κεριά 5 λεπτών της τελευταίας συνεδρίασης ({day.index[-1]:%d/%m/%Y}, ώρα Ελλάδας). "
                       + ("Μετοχές Αθήνας: καθυστέρηση ~15 λεπτών." if ticker.upper().endswith(".AT") else ""))
    with c_static:
        st.caption("Στατικό διάγραμμα με έτοιμους δείκτες (όπως το «Τεχν. Αν. Στατικό» του Capital): κεριά, "
                   "μέσοι όροι 50/200, όγκος, RSI 14, RSI 7, Stoch RSI και MACD, μαζί με την πρόγνωση 20 ημερών.")
        sp = st.segmented_control("Εύρος", ["3Μ", "6Μ", "1Ε", "2Ε", "5Ε"], default="1Ε", key="static_rng")
        sw = {"3Μ": 0.25, "6Μ": 0.5, "1Ε": 1, "2Ε": 2, "5Ε": 5}[sp or "1Ε"]
        sfig = PL.pro_chart(df, ticker, fc, "Κεριά", ["SMA 50", "SMA 200", "Πρόγνωση 20 ημ."],
                            ["Όγκος", "RSI", "RSI 7", "Stoch RSI", "MACD"], False, False, int(sw * ANN),
                            crypto=bool(fc.get("crypto")))
        st.plotly_chart(sfig, width="stretch", config={"staticPlot": True})
    with c_ms:
        st.markdown("Λήψη των ημερήσιων τιμών σε **μορφή Metastock (ASCII)** για να τις φορτώσεις σε Metastock, "
                    "AmiBroker ή άλλο πρόγραμμα τεχνικής ανάλυσης.")
        msym = ticker.upper().removesuffix(".AT")
        ms = pd.DataFrame({"<TICKER>": msym, "<PER>": "D", "<DTYYYYMMDD>": df.index.strftime("%Y%m%d"),
                           "<OPEN>": df.Open.round(4), "<HIGH>": df.High.round(4), "<LOW>": df.Low.round(4),
                           "<CLOSE>": df.Close.round(4), "<VOL>": df.Volume.fillna(0).astype("int64")})
        st.dataframe(ms.tail(10)[::-1], hide_index=True, width="stretch")
        st.caption(f"{len(ms):,} ημέρες, από {df.index[0]:%d/%m/%Y} έως {df.index[-1]:%d/%m/%Y}.")
        st.download_button(f"⬇️ Λήψη {msym}.txt (Metastock ASCII)", ms.to_csv(index=False).encode(),
                           f"{msym}.txt", "text/plain", key="ms_dl", type="primary")
    with c_draw:
        st.caption("Εδώ ό,τι σχεδιάζεις (γραμμές, ζώνες, σημειώσεις, ελεύθερο σχέδιο) **αποθηκεύεται αυτόματα για πάντα**, "
                   "ανά σύμβολο, με ιστορικό εκδόσεων για επαναφορά. Τα βρίσκεις και στο «Αποθηκευμένες αναλύσεις → "
                   "✏️ Τα σχέδιά μου».")
        k1, k2, k3 = st.columns([3, 2, 1])
        interval = k1.segmented_control("Διάστημα κεριού", list(M.INTERVALS), key="iv") or "Ημέρα"
        kind = k2.selectbox("Τύπος", PL.KINDS, key="kind", help=glossary.short("Κεριά"))
        log = k3.toggle("Λογαριθμική", key="log")
        intraday = isinstance(M.INTERVALS[interval], tuple)
        k4, k5, k6 = st.columns([3, 3, 2])
        overlays = k4.multiselect("Δείκτες στην τιμή", PL.OVERLAYS, key="ovl", help=glossary.overlays_help())
        panels = k5.multiselect("Πάνελ κάτω", PL.PANELS, key="pnl", help=glossary.panels_help())
        win_lab = k6.selectbox("Εύρος", list(WIN), key="win", disabled=intraday)
        try:
            if intraday:
                cdf = intraday_data(ticker, interval)
                window = None
            elif M.INTERVALS[interval] in ("W", "ME"):
                cdf = TA.resample(df, M.INTERVALS[interval])
                window = None if WIN[win_lab] is None else max(int(WIN[win_lab] * (52 if interval == "Εβδομάδα" else 12)), 12)
            else:
                cdf = df
                window = None if WIN[win_lab] is None else int(WIN[win_lab] * ANN)
            TF = {"5 λεπτά": "5m", "15 λεπτά": "15m", "1 ώρα": "1h", "Ημέρα": "1D", "Εβδομάδα": "1W", "Μήνας": "1M"}
            dfig = PL.pro_chart(cdf, ticker, fc if interval == "Ημέρα" else None, kind, overlays, panels, log,
                                intraday, window, crypto=bool(fc.get("crypto")), tf=TF.get(interval, interval))
            draw_panel(dfig, ticker, cdf, interval, log)
            st.caption("🖱️ Σύρε για μετακίνηση, ροδέλα για zoom, διπλό κλικ για επαναφορά.")
        except Exception as e:
            st.error(f"Δεν ήταν δυνατή η δημιουργία του διαγράμματος: {e}")
    # για την αποθήκευση ανάλυσης στο χαρτοφυλάκιο κρατάμε ένα στατικό διάγραμμα με την πρόγνωση
    fig = PL.pro_chart(df, ticker, fc, window=ANN)
    drawchart.apply(fig, db.get_drawings(user["id"], ticker))     # η αποθηκευμένη ανάλυση κρατάει και τα σχέδια

    st.markdown("#### Βασικά στοιχεία")
    left, right = st.columns(2)
    left.dataframe(pd.DataFrame({"": ["Προηγ. κλείσιμο", "Εύρος ημέρας", "Εύρος 52 εβδομάδων", "Όγκος",
                                      "Μέσος όγκος (3 μήνες)"],
                                 " ": [f"{ks['Προηγ. κλείσιμο']:,.2f}", "{:,.2f} – {:,.2f}".format(*ks["Εύρος ημέρας"]),
                                       "{:,.2f} – {:,.2f}".format(*ks["Εύρος 52 εβδ."]), M.fmt_big(ks["Όγκος"]),
                                       M.fmt_big(ks["Μέσος όγκος (3μ)"])]}),
                   hide_index=True, width="stretch")
    perf = pd.DataFrame({"Απόδοση": list(ks["Απόδοση"]), "%": list(ks["Απόδοση"].values())})
    right.dataframe(perf.style.map(lambda v: f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777777'}",
                                   subset=["%"]).format({"%": "{:+.1%}"}, na_rep="–"),
                    hide_index=True, width="stretch")

# ------------------------- τεχνική περίληψη -------------------------
with tab_tech:
    st.caption("Σε στυλ «πίνακα σημάτων»: πόσοι κινητοί μέσοι και ταλαντωτές δείχνουν αγορά ή πώληση. "
               "⚠️ **Ενημερωτικό:** στους ελέγχους μας (39 θεωρίες, 2014–2026) τέτοια σήματα **δεν προέβλεψαν** "
               "την κατεύθυνση. Η απόφαση της εφαρμογής είναι η **Προτεινόμενη θέση**.")
    glossary.expander(keys=["SMA", "EMA", "RSI", "RSI 7", "Stoch RSI", "MACD", "Stochastic", "Bollinger", "Pivot"])
    frames = {"Ημέρα": df, "Εβδομάδα": TA.resample(df, "W"), "Μήνας": TA.resample(df, "ME")}
    try:
        frames = {"1 ώρα": intraday_data(ticker, "1 ώρα"), **frames}
    except Exception:
        pass
    summ = {k: TA.summary(v) for k, v in frames.items()}
    summ = {k: v for k, v in summ.items() if v}
    st.dataframe([{"Διάστημα": k, "Κινητοί μέσοι": f"{v['ma']['label']} ({v['ma']['buy']}↑/{v['ma']['sell']}↓)",
                   "Ταλαντωτές": f"{v['osc']['label']} ({v['osc']['buy']}↑/{v['osc']['sell']}↓/{v['osc']['neutral']}–)",
                   "Σύνοψη": v["label"]} for k, v in summ.items()], hide_index=True, width="stretch")
    uistate.ensure("tf", list(summ), "Ημέρα")
    tf = st.segmented_control("Λεπτομέρειες για", list(summ), key="tf") or next(iter(summ))
    sm = summ[tf]
    g1, g2, g3 = st.columns(3)
    g1.plotly_chart(PL.gauge(sm["ma"]["score"], "Κινητοί μέσοι"), width="stretch", config={"displayModeBar": False})
    g2.plotly_chart(PL.gauge(sm["score"], "Σύνοψη"), width="stretch", config={"displayModeBar": False})
    g3.plotly_chart(PL.gauge(sm["osc"]["score"], "Ταλαντωτές"), width="stretch", config={"displayModeBar": False})
    sig_col = lambda v: f"color: {'#1a9850' if v == TA.BUY else '#d73027' if v == TA.SELL else '#777777'}"
    t1, t2 = st.columns(2)
    with t1:
        st.markdown("**Κινητοί μέσοι**")
        mdf = pd.DataFrame(sm["ma"]["rows"]).rename(columns={"name": "Δείκτης", "value": "Τιμή", "signal": "Σήμα"})
        st.dataframe(mdf.style.map(sig_col, subset=["Σήμα"]).format({"Τιμή": "{:,.2f}"}), hide_index=True,
                     width="stretch")
    with t2:
        st.markdown("**Ταλαντωτές**")
        odf = pd.DataFrame(sm["osc"]["rows"]).rename(columns={"name": "Δείκτης", "value": "Τιμή", "signal": "Σήμα"})
        st.dataframe(odf.style.map(sig_col, subset=["Σήμα"]).format({"Τιμή": "{:,.2f}"}), hide_index=True,
                     width="stretch")
    st.markdown("**Σημεία στήριξης / αντίστασης (pivot)** – από το προηγούμενο ολοκληρωμένο κερί")
    st.dataframe(TA.pivots(frames[tf]).style.format("{:,.2f}", na_rep="–"), width="stretch")
    st.markdown("**Σχηματισμοί κεριών** (τελευταία 15 κεριά)")
    pats = TA.patterns(frames[tf])
    if pats:
        P = pd.DataFrame(pats).rename(columns={"date": "Ημερομηνία", "pattern": "Σχηματισμός", "signal": "Ένδειξη"})
        P["Ημερομηνία"] = P["Ημερομηνία"].dt.strftime("%d/%m/%Y %H:%M" if tf == "1 ώρα" else "%d/%m/%Y")
        st.dataframe(P.style.map(lambda v: f"color: {'#1a9850' if v == TA.UPS else '#d73027' if v == TA.DOWNS else '#777777'}",
                                 subset=["Ένδειξη"]), hide_index=True, width="stretch")
    else:
        st.caption("Κανένας κλασικός σχηματισμός στα τελευταία κεριά.")

    st.markdown(f"#### 📚 Οι {fc['n_theories']} θεωρίες της έρευνας")
    fam_cols = st.columns(len(fc["family_mean"]))
    for col, (fam, v) in zip(fam_cols, fc["family_mean"].items()):
        col.metric(fam, f"{v:+.1f}", "ανοδικά" if v > 0.3 else "καθοδικά" if v < -0.3 else "ουδέτερα", delta_color="off",
                   delta_arrow="off")
    show = st.segmented_control("Εμφάνιση", ["Με αποδεδειγμένη αξία", "Όλες"], default="Με αποδεδειγμένη αξία") \
        or "Με αποδεδειγμένη αξία"
    for fam in fc["family_mean"]:
        rows = [r for r in fc["theories"] if r["family"] == fam and (show == "Όλες" or r["grade"] in ("risk", "edge"))]
        if not rows:
            continue
        with st.expander(f"{fam} ({len(rows)})", expanded=(fam == "Τάση")):
            for r in rows:
                icon = {2: "🟩🟩", 1: "🟩", 0: "⬜", -1: "🟥", -2: "🟥🟥"}[max(-2, min(2, r["score"]))]
                st.markdown(f"{icon} **{r['theory']}** `{r['score']:+d}` · {F.GRADE_LABEL[r['grade']]}  \n"
                            f"<small>{r['source']} — {r['evidence']}</small>", unsafe_allow_html=True)
    st.caption("🛡️ = ιστορικά προέβλεπε αυξημένο ρίσκο όταν ήταν αρνητική · 🎯 = μικρό αλλά σταθερό "
               "βραχυπρόθεσμο πλεονέκτημα · Οι υπόλοιπες δεν έδειξαν προβλεπτική αξία στους ελέγχους μας.")

# ------------------------- πρόγνωση -------------------------
with tab_fc:
    glossary.expander("📖 Τι σημαίνουν θέση, εύρος, κίνδυνος;", ["Προτεινόμενη θέση", "Εύρος 68% / 95%",
                                                               "Κίνδυνος πτώσης", "Μεταβλητότητα"])
    _cl = cost_line(user["id"], ticker, 1000.0, float(last.Close))
    if _cl:
        st.caption("💶 " + _cl + " · σύγκριση όλων στη σελίδα «Προμήθειες»")
    st.markdown("#### 🔮 Πρόγνωση 20 ημερών")
    p1, p2, p3 = st.columns(3)
    p1.metric("Εύρος 68%", f"{lo68:,.2f} – {hi68:,.2f}")
    p2.metric("Εύρος 95%", f"{lo95:,.2f} – {hi95:,.2f}")
    p3.metric("Ιστορικά ψηλότερα σε 20 ημ.", f"{fc['base_up']:.0%}" if fc["base_up"] == fc["base_up"] else "–",
              help="Πόσο συχνά, στο ιστορικό της μετοχής, η τιμή ήταν ψηλότερα μετά από 20 ημέρες.")
    for line_ in F.explain(fc):
        st.markdown(f"- {line_}")
    st.caption("Το εύρος και ο κίνδυνος ελέγχθηκαν σε δεδομένα 2014–2026 που το μοντέλο δεν είχε δει, και βγήκαν "
               "ακριβή. Η **κατεύθυνση** όμως δεν προβλέπεται αξιόπιστα από καμία θεωρία τεχνικής ανάλυσης.")
    if rel:
        st.markdown(f"#### Πόσο αξιόπιστη ήταν η πρόγνωση εδώ: {rel['grade']}")
        r1, r2, r3 = st.columns(3)
        r1.metric("Εντός εύρους 68%", f"{rel['in68']:.0%}", "στόχος 68%", delta_color="off", delta_arrow="off")
        r2.metric("Εντός εύρους 95%", f"{rel['in95']:.0%}", "στόχος 95%", delta_color="off", delta_arrow="off")
        r3.metric("Πτώσεις >10%: προβλέφθηκαν / έγιναν", f"{rel['risk_pred']:.0%} / {rel['risk_real']:.0%}",
                  f"AUC {rel['auc']:.2f}" if rel["auc"] == rel["auc"] else f"{rel['events']} γεγονότα",
                  delta_color="off", delta_arrow="off")
        st.caption(f"Υπολογισμός στο δικό της ιστορικό ({rel['years']} έτη, {rel['n']} ημέρες), με τους ίδιους κανόνες που "
                   "τρέχουν τώρα. Αν η αξιοπιστία είναι χαμηλή, βάλε μεγαλύτερο περιθώριο ασφαλείας.")
    st.markdown("#### Πώς θα είχε πάει η προτεινόμενη θέση (backtest)")
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Ετήσια απόδοση", f"{bt['cagr']:+.1%}", f"κράτηση {bt['cagr_hold']:+.1%}", delta_color="off", delta_arrow="off")
    b2.metric("Μέγ. πτώση", f"{bt['max_dd']:.1%}", f"κράτηση {bt['max_dd_hold']:.1%}", delta_color="off", delta_arrow="off")
    b3.metric("Sharpe", f"{bt['sharpe']:.2f}", f"κράτηση {bt['sharpe_hold']:.2f}", delta_color="off", delta_arrow="off")
    b4.metric("Αλλαγές θέσης", bt["changes"])
    st.line_chart({"Προτεινόμενη θέση": bt["equity"], "Αγορά & κράτηση": bt["hold"]}, height=250)
    st.caption("Με προμήθεια 0,1% ανά αλλαγή. Τα μετρητά εκτός αγοράς υπολογίζονται με 0% τόκο. "
               "Οι αποδόσεις του παρελθόντος δεν εγγυώνται τις μελλοντικές.")

# ------------------------- εταιρεία -------------------------
with tab_co:
    fund = ks.get("Θεμελιώδη", {})
    if fund:
        f_cols = st.columns(4)
        items = [(k, v) for k, v in fund.items() if k not in ("Περιγραφή", "Ιστοσελίδα", "Τύπος")]
        for i, (k, v) in enumerate(items):
            if k == "Κεφαλαιοποίηση":
                v = M.fmt_big(v)
            elif k == "Μερισματική απόδοση":
                v = f"{v:.2f}%" if v > 1 else f"{v:.2%}"
            elif isinstance(v, float):
                v = f"{v:,.2f}"
            f_cols[i % 4].metric(k, v)
        if fund.get("Περιγραφή"):
            with st.expander("Για την εταιρεία"):
                st.write(fund["Περιγραφή"])
                if fund.get("Ιστοσελίδα"):
                    st.markdown(f"[{fund['Ιστοσελίδα']}]({fund['Ιστοσελίδα']})")
    else:
        st.caption("Δεν υπάρχουν θεμελιώδη στοιχεία για αυτό το σύμβολο.")

# ------------------------- οικονομικά / αναλυτές / ETF -------------------------
def _money(v):
    return "–" if v is None or v != v else M.fmt_big(v)


if extra and not is_fund:
    with tab_extra[0]:
        per = st.segmented_control("Περίοδος", ["Ετήσια", "Τριμηνιαία"], key="fin_per") or "Ετήσια"
        fin = financials_c(ticker, per == "Τριμηνιαία")
        if not fin or all(v.empty for v in fin.values()):
            st.info("Δεν υπάρχουν οικονομικές καταστάσεις για αυτό το σύμβολο.")
        else:
            for key, title in (("income", "Αποτελέσματα χρήσης"), ("balance", "Ισολογισμός"), ("cashflow", "Ταμειακές ροές")):
                T_ = fin.get(key)
                if T_ is None or T_.empty:
                    continue
                st.markdown(f"**{title}**")
                fmt = {c: (lambda v: "–" if v != v else (f"{v:,.2f}" if abs(v) < 1000 else M.fmt_big(v))) for c in T_.columns}
                st.dataframe(T_.style.format(fmt), width="stretch")
            if "income" in fin and "Έσοδα" in fin["income"].index:
                inc = fin["income"]
                ch = pd.DataFrame({k: inc.loc[k] for k in ("Έσοδα", "Καθαρά κέρδη") if k in inc.index})
                st.bar_chart(ch, stack=False, height=260)
            if not fin["ratios"].empty:
                st.markdown("**Δείκτες**")
                st.dataframe(fin["ratios"].style.format(lambda v: "–" if v != v else f"{v:.1%}"), width="stretch")
            st.caption("Στο νόμισμα αναφοράς της εταιρείας. Πηγή: Yahoo Finance. Τα στοιχεία είναι γεγονότα του "
                       "παρελθόντος, όχι εκτιμήσεις.")
    with tab_extra[1]:
        an = analysts_c(ticker)
        if not an:
            st.info("Δεν υπάρχουν εκτιμήσεις αναλυτών για αυτό το σύμβολο.")
        else:
            tg = an.get("targets", {})
            if tg:
                cur = tg.get("current") or float(last.Close)
                a1, a2, a3, a4 = st.columns(4)
                a1.metric("Μέση τιμή-στόχος", f"{tg.get('mean', float('nan')):,.2f}",
                          f"{tg['mean'] / cur - 1:+.1%} από τώρα" if tg.get("mean") else None)
                a2.metric("Διάμεση", f"{tg.get('median', float('nan')):,.2f}")
                a3.metric("Χαμηλότερη", f"{tg.get('low', float('nan')):,.2f}")
                a4.metric("Υψηλότερη", f"{tg.get('high', float('nan')):,.2f}")
            rc = an.get("recs")
            if rc is not None and not rc.empty:
                r0 = rc.iloc[0]
                lab = {"strongBuy": "Ισχυρή αγορά", "buy": "Αγορά", "hold": "Διακράτηση", "sell": "Πώληση",
                       "strongSell": "Ισχυρή πώληση"}
                cnt = pd.Series({lab[k]: int(r0.get(k, 0) or 0) for k in lab})
                st.markdown(f"**Συστάσεις αναλυτών ({int(cnt.sum())})**")
                import plotly.graph_objects as go
                rf = go.Figure(go.Bar(x=cnt.values[::-1], y=cnt.index[::-1], orientation="h", text=cnt.values[::-1],
                                      marker_color=["#d73027", "#fc8d59", "#bdbdbd", "#91cf60", "#1a9850"]))
                rf.update_layout(height=220, margin=dict(l=10, r=10, t=10, b=10))
                st.plotly_chart(rf, width="stretch", config={"displayModeBar": False})
            if an.get("eps") is not None:
                st.markdown("**Εκτιμήσεις κερδών ανά μετοχή (EPS)**")
                st.dataframe(an["eps"], width="stretch")
            if an.get("changes") is not None:
                st.markdown("**Πρόσφατες αλλαγές συστάσεων**")
                st.dataframe(an["changes"], hide_index=True, width="stretch")
            st.warning("⚠️ Οι τιμές-στόχοι αναλυτών είναι **γνώμες τρίτων**, συχνά υπεραισιόδοξες, και ιστορικά πέφτουν "
                       "έξω συχνά. Δεν είναι εκτίμηση της εφαρμογής ούτε σύσταση.")
            st.caption("Πηγή: Yahoo Finance (συγκεντρωτικά στοιχεία αναλυτών).")

if is_fund:
    with tab_extra[0]:
        ef = etf_c(ticker)
        if not ef:
            st.info("Δεν βρέθηκαν στοιχεία για αυτό το ETF/αμοιβαίο.")
        else:
            e1, e2, e3 = st.columns(3)
            e1.metric("Ετήσιο κόστος (TER)", f"{ef['expense']:.2%}" if ef.get("expense") is not None else "–",
                      help="Αφαιρείται κάθε χρόνο από την αξία του ταμείου.")
            e2.metric("Μέγεθος (ενεργητικό)", _money(ef.get("aum")))
            ov = ef.get("overview", {})
            e3.metric("Κατηγορία", ov.get("Κατηγορία") or "–")
            if ov.get("Εταιρεία"):
                st.caption(f"Εταιρεία διαχείρισης: {ov['Εταιρεία']}")
            c_1, c_2 = st.columns(2)
            if ef.get("sectors"):
                with c_1:
                    st.markdown("**Κλάδοι**")
                    st.bar_chart(pd.Series(ef["sectors"]).sort_values(), horizontal=True, height=300)
            if ef.get("assets"):
                with c_2:
                    st.markdown("**Κατηγορίες περιουσιακών στοιχείων**")
                    st.dataframe(pd.Series(ef["assets"], name="Βάρος").to_frame().style.format("{:.1%}"), width="stretch")
            if ef.get("holdings") is not None:
                st.markdown("**Μεγαλύτερες συμμετοχές**")
                st.dataframe(ef["holdings"], width="stretch",
                             column_config={"Βάρος": st.column_config.ProgressColumn(format="percent", min_value=0,
                                                                                     max_value=float(ef["holdings"]["Βάρος"].max()))})
            st.caption("Πηγή: Yahoo Finance. Το κόστος και η σύνθεση αλλάζουν – επιβεβαίωσε στο KID/ενημερωτικό του ταμείου.")

# ------------------------- κοινότητα -------------------------
if is_gr:
    with tab_extra[-1]:
        import athex as X

        @st.cache_data(ttl=600, show_spinner=False)
        def _gr_feed(kind):
            items = X.fetch(kind)
            try:
                db.save_athex_names(X.names_from(items))
            except Exception:
                pass
            return items

        _gn = db.get_athex_names().get(ticker.upper(), "") or X.SEED.get(ticker.upper(), "")
        _names = [n for n in (_gn, name) if n]
        stt = X.status()
        st.caption(f"{'🟢' if stt['open'] else '⚪'} Χρηματιστήριο Αθηνών: {stt['text']}")
        st.markdown("**📢 Ανακοινώσεις & εταιρικές πράξεις** (Euronext Athens)")
        mine = X.for_symbol(_gr_feed("announcements") + _gr_feed("corporate"), ticker, _names)
        mine.sort(key=lambda i: i["when"] if pd.notna(i["when"]) else pd.Timestamp(0, tz=X.TZ), reverse=True)
        if not mine:
            st.caption("Καμία ανακοίνωση στις πιο πρόσφατες του χρηματιστηρίου.")
        for i in mine[:20]:
            tag = "💶 " if X.is_distribution(i) else ""
            st.markdown(f"- {tag}[{i['title']}]({i['url']}) · <span style='color:#777'>"
                        f"{i['when'].strftime('%d/%m %H:%M') if pd.notna(i['when']) else ''}</span>" + (f" · [PDF]({i['pdf']})" if i.get("pdf") else ""),
                        unsafe_allow_html=True)
        st.markdown("[Όλες οι ανακοινώσεις εισηγμένων ↗](https://athens.euronext.com/en/more-options/announcements-companies)")
        st.page_link("views/athex.py", label="Όλο το Χρηματιστήριο Αθηνών", icon=":material/flag:")

with tab_comm:
    sent = db.sentiment(ticker)
    mv = db.my_vote(user["id"], ticker)
    v1, v2, v3 = st.columns([2, 1, 1])
    if sent["total"]:
        v1.metric("Γνώμη χρηστών (30 ημ.)", f"{sent['bull']:.0%} ανοδικοί", f"{sent['total']} ψήφοι",
                  delta_color="off", delta_arrow="off")
    else:
        v1.metric("Γνώμη χρηστών (30 ημ.)", "–", "καμία ψήφος ακόμα", delta_color="off", delta_arrow="off")
    if v2.button("📈 Ανοδικός" + (" ✓" if mv == 1 else ""), width="stretch", key="vote_up"):
        db.set_vote(user["id"], ticker, 0 if mv == 1 else 1)
        st.rerun()
    if v3.button("📉 Πτωτικός" + (" ✓" if mv == -1 else ""), width="stretch", key="vote_dn"):
        db.set_vote(user["id"], ticker, 0 if mv == -1 else -1)
        st.rerun()
    st.caption("Η γνώμη των χρηστών **δεν** είναι πρόβλεψη ούτε σύσταση – συχνά λέει το αντίθετο από ό,τι γίνεται.")
    with st.form("comment", clear_on_submit=True):
        body = st.text_area("Γράψε σχόλιο", max_chars=1000, placeholder="Τι σκέφτεσαι για αυτή τη μετοχή; "
                            "Χωρίς συνδέσμους, χωρίς προσωπικά δεδομένα.")
        st.caption("Απαγορεύεται: παραπλανητικές πληροφορίες, «pump & dump», εσωτερική πληροφόρηση, διαφήμιση, "
                   "προσβολές. Δες τους Όρους χρήσης.")
        if st.form_submit_button("Δημοσίευση", type="primary"):
            try:
                db.add_comment(user["id"], ticker, user.get("display_name") or f"Χρήστης #{user['id']}", body)
                st.success("Δημοσιεύτηκε.")
            except ValueError as e:
                st.error(str(e))
    cms = db.list_comments(ticker)
    if not cms:
        st.caption("Κανένα σχόλιο ακόμα.")
    for cm in cms:
        with st.container(border=True):
            st.markdown(f"**{cm['author']}** · <small>{cm['created_at']:%d/%m/%Y %H:%M}</small>", unsafe_allow_html=True)
            st.text(cm["body"])
            b1, b2, _ = st.columns([1, 1, 4])
            if cm["user_id"] == user["id"]:
                if b1.button("Διαγραφή", key=f"del_{cm['id']}"):
                    db.delete_own_comment(user["id"], cm["id"])
                    st.rerun()
            elif b2.button("🚩 Αναφορά", key=f"rep_{cm['id']}"):
                st.toast("Ευχαριστούμε – η αναφορά καταγράφηκε." if db.report_comment(cm["id"], user["id"])
                         else "Το έχεις ήδη αναφέρει.")

# ------------------------- αποθήκευση -------------------------
st.divider()
st.markdown("#### 💾 Αποθήκευση στο χαρτοφυλάκιο")
with st.form("save", clear_on_submit=True):
    _fl = db.list_folders(user["id"])
    _fm = {f["id"]: f["path"] for f in _fl}
    s1, s2 = st.columns(2)
    save_folder = s1.selectbox("Φάκελος", [None] + list(_fm), key="save_folder",
                               format_func=lambda f: "📥 Χωρίς φάκελο" if f is None else f"📁 {_fm[f]}")
    new_folder = s2.text_input("…ή νέος φάκελος", max_chars=80, placeholder="π.χ. Τεχνολογία",
                               help="Αν γράψεις όνομα, δημιουργείται (μέσα στον φάκελο που διάλεξες αριστερά).")
    note = st.text_area("Σημείωση (προαιρετικά)", placeholder="π.χ. Να το ξαναδώ μετά τα αποτελέσματα τριμήνου")
    cols = st.columns(2)
    save = cols[0].form_submit_button("Αποθήκευση ανάλυσης", type="primary", width="stretch")
    watch = cols[1].form_submit_button("Προσθήκη στη λίστα παρακολούθησης", width="stretch")
if save:
    if new_folder.strip():
        try:
            save_folder = db.create_folder(user["id"], new_folder, save_folder)
        except ValueError:       # υπάρχει ήδη → χρησιμοποίησέ τον
            save_folder = next((f["id"] for f in db.list_folders(user["id"])
                                if f["name"].lower() == new_folder.strip().lower()
                                and f["parent_id"] == save_folder), save_folder)
    db.save_analysis(
        user["id"], ticker=ticker, name=name, exchange=f"{exch.country} – {exch.name}", period=period,
        data_date=fc["date"], price=float(last.Close),
        score=int(round(fc["exposure"] * 100)), decision=f"Θέση {fc['exposure']:.0%} · {fc['action']}",
        verdicts=[{"theory": r["theory"], "score": r["score"], "text": f"{r['source']} — {r['evidence']}"}
                  for r in fc["theories"]],
        backtest={"strategy": bt["strategy"], "buy_hold": bt["buy_hold"], "max_dd": bt["max_dd"],
                  "max_dd_hold": bt["max_dd_hold"], "sharpe": bt["sharpe"], "sharpe_hold": bt["sharpe_hold"],
                  "trades": bt["changes"],
                  "forecast": {"range68": fc["range68"], "range95": fc["range95"], "drop_risk": fc["drop_risk"],
                               "exposure": fc["exposure"], "vol": fc["vol"], "target_vol": target_vol}},
        figure_json=fig.to_json(), note=note, folder_id=save_folder)
    st.success(f"Η ανάλυση του {ticker} αποθηκεύτηκε.")
    st.page_link("views/portfolio.py", label="Άνοιγμα αποθηκευμένων αναλύσεων", icon=":material/folder_special:")
if watch:
    db.add_watch(user["id"], ticker)
    st.success(f"Το {ticker} μπήκε στη λίστα παρακολούθησης.")

uistate.persist("analyze")
