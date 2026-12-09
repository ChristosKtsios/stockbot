"""Αναζήτηση μετοχής → διάγραμμα (όπως στο Capital.gr) → επεξεργασία και αποθήκευση."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

import analysis as A
import athex as AX
import crypto as CR
import db
import design
import drawchart
import glossary
import market as M
import plotting as PL
import technicals as TA
import tvchart
import uistate
from exchanges import exchange_of

user = st.session_state.user


@st.cache_data(ttl=60, show_spinner=False)
def load(ticker):
    return A.get_data(ticker, "10y")


@st.cache_data(ttl=60, show_spinner=False)
def intraday_data(ticker, label):
    return M.intraday(ticker, label)


@st.cache_data(ttl=3600, show_spinner=False)
def search(q):
    """Ελληνικά ονόματα του ΧΑ (π.χ. «Πειραιώς», «ΔΕΗ», greeklish) + αναζήτηση Yahoo για όλο τον κόσμο."""
    try:
        gr = [(s, n, "ATH") for s, n in AX.search(q, None, db.get_athex_names(), limit=8)]
    except Exception:
        gr = []
    seen = {s for s, _, _ in gr}
    return gr + [r for r in A.search_ticker(q, max_results=20) if r[0] not in seen]


@st.cache_data(ttl=900, show_spinner=False)
def athex_all():
    return AX.all_stocks()


def looks_like_symbol(q: str) -> bool:
    """«OPAP.AT», «AAPL», «^GSPC» = σύμβολο. Ελληνικά (π.χ. «ΔΕΗ») = όνομα → αναζήτηση."""
    if not q.isascii() or " " in q.strip():
        return False
    return q.isupper() or "." in q or any(ch.isdigit() for ch in q) or q.startswith("^")


POPULAR = {"ΟΠΑΠ": "OPAP.AT", "ΔΕΗ": "PPC.AT", "Πειραιώς": "TPEIR.AT", "Εθνική": "ETE.AT", "Jumbo": "BELA.AT",
           "Metlen": "MTLN.AT", "Apple": "AAPL", "Nvidia": "NVDA", "Bitcoin": "BTC-EUR"}

# ------------------------- αναζήτηση -------------------------
if "open_ticker" in st.session_state:                      # ήρθε από άλλη σελίδα / τη γρήγορη αναζήτηση
    st.session_state["q_input"] = st.session_state.pop("open_ticker")
uistate.bind("analyze", {"q_input": ("", None)})             # θυμάται το τελευταίο σύμβολο
if "pick_pop" in st.session_state and st.session_state.pick_pop:     # πάτημα σε γρήγορη επιλογή
    st.session_state["q_input"] = POPULAR[st.session_state.pick_pop]
    st.session_state.pick_pop = None
if not st.session_state.get("q_input"):
    design.hero("Ποια μετοχή κοιτάμε σήμερα;",
                "Γράψε όνομα ή σύμβολο: ελληνικές μετοχές, ξένες αγορές, δείκτες, κρυπτονομίσματα.")
q = st.text_input("Εταιρεία ή σύμβολο", key="q_input", placeholder="π.χ. ΟΠΑΠ, Πειραιώς, Jumbo, Apple, BTC",
                  label_visibility="collapsed" if not st.session_state.get("q_input") else "visible")

ticker = None
if q.strip():
    q = q.strip()
    if q.upper() in CR.COINS:
        ticker = q.upper() + "-EUR"
    elif CR.is_crypto(q.upper()) or looks_like_symbol(q):
        ticker = q.upper()
    else:
        results = search(q)
        if not results:
            st.warning("Δεν βρέθηκαν αποτελέσματα. Δοκίμασε άλλο όνομα ή γράψε το σύμβολο.")
        else:
            opts = {f"{s} – {n}  ·  {exchange_of(s).country}": s for s, n, _ in results}
            ticker = opts[st.selectbox(f"Αποτελέσματα ({len(opts)})", list(opts))]

if not ticker:
    st.pills("Γρήγορη επιλογή", list(POPULAR), key="pick_pop", label_visibility="collapsed")
    try:
        _all = athex_all()
    except Exception:
        _all = None
    if _all is not None and not _all.empty:
        _m = _all.dropna(subset=["Τιμή", "Μεταβολή %"])
        _m = _m.reindex(_m["Μεταβολή %"].abs().sort_values(ascending=False).index).head(30)
        design.tape([(s.removesuffix(".AT"), p, c) for s, p, c in zip(_m["Σύμβολο"], _m["Τιμή"], _m["Μεταβολή %"])])
        st.markdown("#### Χρηματιστήριο Αθηνών")
    if _all is None or _all.empty:
        st.info("Η λίστα των ελληνικών μετοχών δεν είναι διαθέσιμη αυτή τη στιγμή — γράψε το όνομα στην αναζήτηση.")
    else:
        flt = st.text_input("Φίλτρο λίστας", placeholder="Φίλτρο: γράψε π.χ. «τράπεζ» ή «ενέργεια»", key="ax_flt",
                            label_visibility="collapsed", icon=":material/filter_list:")
        v = _all
        if flt.strip():
            f = AX.norm(flt)
            v = _all[[f in AX.norm(f"{a} {b} {c}")
                      for a, b, c in zip(_all["Σύμβολο"], _all["Όνομα"], _all["Κλάδος"].fillna(""))]]
        st.caption(f"{len(v)} μετοχές, τιμές με καθυστέρηση 15 λεπτών. Πάτα μια γραμμή για να ανοίξει το διάγραμμα.")
        ev = st.dataframe(
            v[["Σύμβολο", "Όνομα", "Τιμή", "Μεταβολή %", "Κλάδος"]].style.format(
                {"Τιμή": "{:,.2f}", "Μεταβολή %": "{:+.2%}"}, na_rep="–").map(
                lambda x: f"color: {'#1a9850' if x > 0 else '#d73027' if x < 0 else '#777'}", subset=["Μεταβολή %"]),
            hide_index=True, width="stretch", height=560, key="ax_pick", on_select="rerun",
            selection_mode="single-row")
        if ev and ev.selection.rows:
            st.session_state.open_ticker = v.iloc[ev.selection.rows[0]]["Σύμβολο"]
            st.session_state.pop("ax_pick", None)
            st.rerun()
    uistate.persist("analyze")
    st.stop()

try:
    with st.spinner(f"Φόρτωση {ticker}…"):
        df, name = load(ticker)
except Exception as e:
    st.error(f"Δεν ήταν δυνατή η φόρτωση του {ticker}: {e}")
    st.stop()

last = df.iloc[-1]
chg = df["Close"].iloc[-1] / df["Close"].iloc[-2] - 1 if len(df) > 1 else 0.0
exch = exchange_of(ticker)
ANN = 365 if CR.is_crypto(ticker) else 252           # ημέρες διαπραγμάτευσης τον χρόνο
data_date = f"{df.index[-1]:%Y-%m-%d}"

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
    drawchart.chart(fig, key=f"dc_{ticker}", config=dict(PL.CHART_CONFIG, displayModeBar=False,
                                                   # μόνο τα σχέδια του χρήστη μετακινούνται (editable=True)·
                                                   # οι γραμμές τιμής/RSI δεν «αρπάζουν» το ποντίκι
                                                   edits={"annotationPosition": True, "annotationTail": True}),
                    uirevision=f"{ticker}|{interval}|{log}", title=f"{ticker}, {_tf.get(interval, interval)}")

    n_all = len(d.get("shapes", [])) + len(d.get("notes", []))
    with st.expander(f"✏️ Σχέδια με κουμπιά ({n_all} αποθηκευμένα)", expanded=False):
        st.caption("Δύο τρόποι: **ελεύθερα** με τα εργαλεία αριστερά στο διάγραμμα (γραμμή, ελεύθερο χέρι, "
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

# ------------------------- κεφαλίδα -------------------------
def _delay_text(t: str) -> str:
    if CR.is_crypto(t) or t.endswith("=X"):
        return "σχεδόν σε πραγματικό χρόνο"
    if "." not in t and not t.startswith("^"):
        return "σε πραγματικό χρόνο"
    return "με καθυστέρηση 15 λεπτών"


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
    design.quote(ticker.removesuffix(".AT") if ticker.endswith(".AT") else ticker, name,
                 f"{exch.country}, {exch.name}",
                 lp, (lp / prev - 1) if prev else 0.0,
                 (f"{when:%H:%M}, " if when is not None else f"Κλείσιμο {df.index[-1]:%d/%m/%Y}, ")
                 + _delay_text(ticker.upper()) + ". Ανανεώνεται κάθε λεπτό.")




live_price()
save_slot = st.container(horizontal=True, horizontal_alignment="right")    # εδώ μπαίνει το κουμπί «Αποθήκευση»

# ------------------------- διάγραμμα -------------------------
CHART_TABS = ["Ιστορικό", "Intraday", "Τεχν. Ανάλυση", "Τεχν. Αν. Στατικό", "Metastock", "✏️ Τα σχέδιά μου"]
WIN = {"3Μ": 0.25, "6Μ": 0.5, "1Ε": 1, "2Ε": 2, "5Ε": 5, "Όλα": None}

def _ini(key, default, opts=None):
    return uistate.initial("analyze", key, default, opts)


def _tab_default():
    """Η προεπιλογή των καρτελών μετέχει στην ταυτότητά τους στο Streamlit: την αλλάζουμε μόνο όταν οι καρτέλες
    δεν υπάρχουν ήδη (αλλιώς θα ξαναφτιάχνονταν σε κάθε αλλαγή)."""
    if "chart_tab" not in st.session_state or "_tab_default" not in st.session_state:
        st.session_state["_tab_default"] = _ini("chart_tab", "Τεχν. Ανάλυση", CHART_TABS)
    return st.session_state["_tab_default"]

tab_chart = st.container()
with tab_chart:
    # όπως στο Capital.gr: Ιστορικό · Intraday · Τεχν. Ανάλυση · Τεχν. Αν. Στατικό · Metastock
    c_hist, c_intra, c_tv, c_static, c_ms, c_draw = st.tabs(
        CHART_TABS, key="chart_tab", on_change="rerun", default=_tab_default())   # τρέχει μόνο η ανοιχτή καρτέλα
    if c_tv.open:
      with c_tv:
          components.html(tvchart.html(ticker), height=800)
          st.caption("Διάγραμμα TradingView: αριστερά τα εργαλεία σχεδίασης (γραμμές, Fibonacci, κείμενο, μέτρηση…), "
                     "πάνω διάστημα (1D, ώρες), τύπος κεριών, **Indicators** (RSI, Stoch RSI, MACD… — στις ρυθμίσεις "
                     "του RSI αλλάζεις 14 ↔ 7), κάτω εύρος και log. ⚠️ Τα σχέδια δεν αποθηκεύονται όταν κλείσεις τη "
                     "σελίδα· για να σχεδιάσεις και να **κρατηθεί για πάντα**, χρησιμοποίησε την καρτέλα "
                     "«✏️ Τα σχέδιά μου».")
    if c_hist.open:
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
    if c_intra.open:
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
              col = design.RISE if chg >= 0 else design.FALL
              fillc = "rgba(14,159,110,0.08)" if chg >= 0 else "rgba(224,70,78,0.08)"
              i1, i2, i3, i4 = st.columns(4)
              i1.metric("Τελευταία", f"{day.Close.iloc[-1]:,.2f}", f"{chg:+.2%}")
              i2.metric("Υψηλό ημέρας", f"{day.High.max():,.2f}")
              i3.metric("Χαμηλό ημέρας", f"{day.Low.min():,.2f}")
              i4.metric("Όγκος ημέρας", M.fmt_big(float(day.Volume.sum())))
              fi = go.Figure()
              lo, hi = float(min(day.Low.min(), prev)), float(max(day.High.max(), prev))
              pad = (hi - lo) * 0.06 or hi * 0.01
              fi.add_bar(x=day.index, y=day.Volume, yaxis="y2", marker_color="rgba(120,128,145,0.22)",
                         marker_line_width=0, name="Όγκος", hovertemplate="Όγκος %{y:,.0f}<extra></extra>")
              fi.add_scatter(x=day.index, y=[lo - pad] * len(day), mode="lines", line=dict(width=0), hoverinfo="skip",
                             showlegend=False)
              fi.add_scatter(x=day.index, y=day.Close, mode="lines", line=dict(color=col, width=2.2), fill="tonexty",
                             fillcolor=fillc, name="Τιμή", hovertemplate="%{x|%H:%M}  ·  %{y:,.2f}<extra></extra>")
              fi.add_hline(y=prev, line_dash="dot", line_color="#9AA3B2", line_width=1,
                           annotation_text=f"Προηγούμενο κλείσιμο {prev:,.2f}", annotation_position="top left",
                           annotation_font=dict(size=11, color="#5B6577"))
              fi.update_layout(height=440, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, hovermode="x unified",
                               plot_bgcolor="white", font=dict(family="Commissioner, sans-serif", color=design.INK),
                               xaxis=dict(showgrid=False, linecolor=design.LINE, tickformat="%H:%M"),
                               yaxis=dict(range=[lo - pad, hi + pad], side="right", gridcolor="#F0F3FA"),
                               yaxis2=dict(overlaying="y", range=[0, float(day.Volume.max()) * 5], visible=False))
              st.plotly_chart(fi, width="stretch", config={"displaylogo": False})
              st.caption(f"Η συνεδρίαση της {day.index[-1]:%d/%m/%Y} ανά 5 λεπτά, ώρα Ελλάδας"
                         + (", με καθυστέρηση 15 λεπτών." if ticker.upper().endswith(".AT") else "."))
    if c_static.open:
      with c_static:
          st.caption("Στατικό διάγραμμα με έτοιμους δείκτες (όπως το «Τεχν. Αν. Στατικό» του Capital): κεριά, "
                     "μέσοι όροι 50/200, όγκος, RSI 14, RSI 7, Stoch RSI και MACD.")
          sp = st.segmented_control("Εύρος", ["3Μ", "6Μ", "1Ε", "2Ε", "5Ε"], default="1Ε", key="static_rng")
          sw = {"3Μ": 0.25, "6Μ": 0.5, "1Ε": 1, "2Ε": 2, "5Ε": 5}[sp or "1Ε"]
          sfig = PL.pro_chart(df, ticker, "Κεριά", ["SMA 50", "SMA 200"],
                              ["Όγκος", "RSI", "RSI 7", "Stoch RSI", "MACD"], False, False, int(sw * ANN))
          st.plotly_chart(sfig, width="stretch", config={"staticPlot": True})
    if c_ms.open:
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
    if c_draw.open:
      with c_draw:
          st.caption("Σχεδίασε με τα εργαλεία αριστερά στο διάγραμμα. Κάθε γραμμή, ζώνη και σημείωση "
                     "**σώζεται αυτόματα για πάντα**, με ιστορικό για επαναφορά.")
          # γραμμή 1: χρόνος (όπως η πάνω μπάρα της TradingView)
          k1, k2, k3 = st.columns([5, 1.6, 1.4], vertical_alignment="bottom")
          interval = k1.segmented_control("Διάστημα κεριού", list(M.INTERVALS), key="iv",
                                           default=_ini("iv", "Ημέρα", list(M.INTERVALS))) or "Ημέρα"
          intraday = isinstance(M.INTERVALS[interval], tuple)
          win_lab = k2.selectbox("Εύρος", list(WIN), key="win", disabled=intraday,
                                 index=list(WIN).index(_ini("win", "1Ε", list(WIN))))
          kind = k3.selectbox("Τύπος", PL.KINDS, key="kind", help=glossary.short("Κεριά"),
                              index=PL.KINDS.index(_ini("kind", PL.KINDS[0], PL.KINDS)))
          # γραμμή 2: δείκτες
          k4, k5, k6 = st.columns([3.2, 3.2, 1.6], vertical_alignment="bottom")
          overlays = k4.multiselect("Δείκτες στην τιμή", PL.OVERLAYS, key="ovl", help=glossary.overlays_help(),
                                    default=_ini("ovl", ["SMA 50", "SMA 200"], PL.OVERLAYS))
          panels = k5.multiselect("Δείκτες κάτω από την τιμή", PL.PANELS, key="pnl", help=glossary.panels_help(),
                                  default=_ini("pnl", ["Όγκος", "RSI"], PL.PANELS))
          log = k6.toggle("Λογαριθμική", key="log", value=bool(_ini("log", False)))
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
              dfig = PL.pro_chart(cdf, ticker, kind, overlays, panels, log, intraday, window,
                                  tf=TF.get(interval, interval))
              draw_panel(dfig, ticker, cdf, interval, log)
              st.caption("Σύρε για μετακίνηση, ροδέλα για zoom, διπλό κλικ για επαναφορά της προβολής.")
          except Exception as e:
              st.error(f"Δεν ήταν δυνατή η δημιουργία του διαγράμματος: {e}")
    # για την αποθήκευση ανάλυσης στο χαρτοφυλάκιο κρατάμε ένα στατικό διάγραμμα με την πρόγνωση
    fig = PL.pro_chart(df, ticker, window=ANN)
    drawchart.apply(fig, db.get_drawings(user["id"], ticker))     # η αποθηκευμένη ανάλυση κρατάει και τα σχέδια


# ------------------------- αποθήκευση (κουμπί δίπλα στην τιμή) -------------------------
with save_slot, st.popover("Αποθήκευση ανάλυσης", icon=":material/bookmark_add:", type="primary"):
    _fm = {f["id"]: f["path"] for f in db.list_folders(user["id"])}
    with st.form("save", clear_on_submit=True, border=False):
        st.caption(f"Κρατά τον {ticker} με τα σχέδιά σου και την τιμή {float(last.Close):,.2f} σε φάκελο της επιλογής σου.")
        save_folder = st.selectbox("Φάκελος", [0] + list(_fm), key="save_folder",
                                   format_func=lambda f: "Χωρίς φάκελο" if not f else _fm[f])
        new_folder = st.text_input("…ή νέος φάκελος", max_chars=80, placeholder="π.χ. Τράπεζες",
                                   help="Αν γράψεις όνομα, δημιουργείται μέσα στον φάκελο που διάλεξες από πάνω.")
        note = st.text_area("Σημείωση (προαιρετικά)", placeholder="π.χ. Στήριξη στα 12 €, να το ξαναδώ μετά τα αποτελέσματα",
                            height=90)
        save = st.form_submit_button("Αποθήκευση", type="primary", width="stretch")
    if save:
        folder = save_folder or None
        if new_folder.strip():
            try:
                folder = db.create_folder(user["id"], new_folder, folder)
            except ValueError:       # υπάρχει ήδη → χρησιμοποίησέ τον
                folder = next((f["id"] for f in db.list_folders(user["id"])
                               if f["name"].lower() == new_folder.strip().lower()
                               and f["parent_id"] == folder), folder)
        db.save_analysis(user["id"], ticker=ticker, name=name, exchange=f"{exch.country} – {exch.name}", period="10y",
                         data_date=data_date, price=float(last.Close), score=0, decision=f"{float(last.Close):,.2f}",
                         verdicts=[], backtest={}, figure_json=fig.to_json(), note=note, folder_id=folder)
        st.success(f"Η ανάλυση του {ticker} αποθηκεύτηκε, μαζί με τα σχέδιά σου.")
        st.page_link("views/portfolio.py", label="Άνοιγμα αποθηκευμένων αναλύσεων", icon=":material/folder_special:")

uistate.persist("analyze")
