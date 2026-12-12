"""Αναζήτηση μετοχής → διάγραμμα (όπως στο Capital.gr) → επεξεργασία και αποθήκευση."""
import pandas as pd
import streamlit as st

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
import klchart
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
        _m = _all.dropna(subset=["Τιμή", "Μεταβολή %"]).sort_values("Μεταβολή %")
        _cols = st.columns(2, gap="large")
        for col, (title, colr, rows) in zip(_cols, (("Μεγαλύτερες άνοδοι", design.RISE, _m[::-1].head(5)),
                                                   ("Μεγαλύτερες πτώσεις", design.FALL, _m.head(5)))):
            with col:
                design.board_head(title, colr)
                for i, (sy, nm, px, ch) in enumerate(zip(rows["Σύμβολο"], rows["Όνομα"], rows["Τιμή"], rows["Μεταβολή %"])):
                    tone = "green" if ch > 0 else "red" if ch < 0 else "gray"
                    if st.button(f"**{sy.removesuffix('.AT')}** · {nm[:26]} · {design.num(px)} · "
                                 f":{tone}[{'▲' if ch > 0 else '▼' if ch < 0 else '•'} {design.pct(ch)}]",
                                 key=f"mv_{colr[1:]}_{i}", width="stretch"):
                        st.session_state.open_ticker = sy
                        st.rerun()
        st.markdown("#### Όλες οι μετοχές του Χρηματιστηρίου Αθηνών")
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
                {"Τιμή": design.num, "Μεταβολή %": design.pct}, na_rep="–").map(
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
        d = f"Επίπεδο {design.num(float(s['y0']))}"
    elif t == "line":
        d = f"Γραμμή {str(s.get('x0'))[:10]} → {str(s.get('x1'))[:10]}"
    elif t == "rect" and s.get("xref") == "paper":
        d = f"Ζώνη {design.num(min(float(s['y0']), float(s['y1'])))} – {design.num(max(float(s['y0']), float(s['y1'])))}"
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
    _tf = TF_GR
    drawchart.chart(fig, key=f"dc_{ticker}", config=dict(PL.CHART_CONFIG, displayModeBar=False,
                                                   # μόνο τα σχέδια του χρήστη μετακινούνται (editable=True)·
                                                   # οι γραμμές τιμής/RSI δεν «αρπάζουν» το ποντίκι
                                                   edits={"annotationPosition": True, "annotationTail": True}),
                    uirevision=f"{ticker}|{interval}|{log}", title=f"{ticker} · {_tf.get(interval, interval)}")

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
    _y = df[df.index >= df.index[-1] - pd.Timedelta(days=365)]
    if prev and abs(lp / prev - 1) > 0.5:          # ασυμφωνία πηγών → μένουμε στο ημερήσιο
        lp, when, prev = float(last.Close), None, float(last.Close) / (1 + chg)
    st.session_state["_shown_px"] = (ticker, lp)        # η αποθήκευση κρατά την τιμή που βλέπει ο χρήστης
    design.quote(ticker.removesuffix(".AT") if ticker.endswith(".AT") else ticker, name,
                 f"{exch.country}, {exch.name}",
                 lp, (lp / prev - 1) if prev else 0.0,
                 (f"{when:%H:%M}, " if when is not None else f"Κλείσιμο {df.index[-1]:%d/%m/%Y}, ")
                 + _delay_text(ticker.upper()) + ". Ανανεώνεται κάθε λεπτό.",
                 stats=[("Άνοιγμα", design.num(float(last.Open))), ("Υψηλό", design.num(float(last.High))),
                        ("Χαμηλό", design.num(float(last.Low))), ("Όγκος", design.num(float(last.Volume or 0), 0))],
                 rng=(float(_y.Low.min()), float(_y.High.max())))




live_price()
save_slot = st.container(horizontal=True, horizontal_alignment="right")    # εδώ μπαίνει το κουμπί «Αποθήκευση»

# ------------------------- διάγραμμα -------------------------
# όπως στο Capital.gr· η «Τεχν. Ανάλυση» είναι το δικό μας (ελληνικό) διάγραμμα που σώζει τα σχέδια

def ta_panel():
    """«Τεχν. Ανάλυση» όπως στο Capital, στα ελληνικά, και κάθε σχέδιο σώζεται."""
    uid, k = user["id"], klchart.key_for(ticker)
    saved = db.get_drawings(uid, k)["shapes"]
    val = st.session_state.get(f"kl_{ticker}")
    sk = f"_kl_seq_{ticker}"
    if val and val.get("seq") and val["seq"] != st.session_state.get(sk):
        st.session_state[sk] = val["seq"]
        new = [o for o in val.get("overlays", []) if isinstance(o, dict)]
        if new != saved:
            try:
                db.save_drawings(uid, k, {"shapes": new, "notes": []})
                saved = new
            except ValueError as e:
                st.error(str(e))
    cur = "€" if ticker.upper().endswith(".AT") else "$" if not exch.suffix else ""
    klchart.chart(df, ticker, name, f"{exch.country} – {exch.name}", cur, saved, key=f"kl_{ticker}")
    st.caption("Εργαλεία σχεδίασης αριστερά (γραμμές, κανάλια, Fibonacci, Gann, κύματα Elliott, ABCD/XABCD, σχήματα, "
               "μαγνήτης, κλείδωμα, απόκρυψη, διαγραφή), δείκτες και ρυθμίσεις επάνω. Κάθε σχέδιο **σώζεται "
               "αυτόματα** και το βρίσκεις ξανά από οποιαδήποτε συσκευή.")

TF_GR = {"5 λεπτά": "5λ", "15 λεπτά": "15λ", "1 ώρα": "1ω", "Ημέρα": "Ημερήσιο", "Εβδομάδα": "Εβδομαδιαίο",
         "Μήνας": "Μηνιαίο"}
CHART_TABS = ["Τεχν. Ανάλυση", "Metastock"]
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
    # όπως στο Capital.gr: «Τεχν. Ανάλυση» (εργαλεία τύπου TradingView) και «Metastock» (διαδραστικό διάγραμμα, χωρίς Java)
    c_ta, c_ms = st.tabs(CHART_TABS, key="chart_tab", on_change="rerun", default=_tab_default())
    if c_ta.open:
      with c_ta:
          ta_panel()
    if c_ms.open:
      with c_ms:
          st.caption("Διαδραστικό διάγραμμα: δείκτες, γραμμές, Fibonacci, κείμενο. Κάθε σχέδιο "
                     "**σώζεται αυτόματα για πάντα**, με ιστορικό για επαναφορά.")
          try:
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
                                        default=_ini("ovl", ["ΚΜΟ 50", "ΚΜΟ 200"], PL.OVERLAYS),
                                        placeholder="Διάλεξε δείκτες")
              panels = k5.multiselect("Δείκτες κάτω από την τιμή", PL.PANELS, key="pnl", help=glossary.panels_help(),
                                      default=_ini("pnl", ["Όγκος", "RSI 14"], PL.PANELS),
                                      placeholder="Διάλεξε δείκτες")
              log = k6.toggle("Λογαριθμική", key="log", value=bool(_ini("log", False)))
              if intraday:
                  cdf = intraday_data(ticker, interval)
                  window = None
              elif M.INTERVALS[interval] in ("W", "ME"):
                  cdf = TA.resample(df, M.INTERVALS[interval])
                  window = None if WIN[win_lab] is None else max(int(WIN[win_lab] * (52 if interval == "Εβδομάδα" else 12)), 12)
              else:
                  cdf = df
                  window = None if WIN[win_lab] is None else int(WIN[win_lab] * ANN)
              dfig = PL.pro_chart(cdf, ticker, kind, overlays, panels, log, intraday, window,
                                  tf=TF_GR.get(interval, interval))
              draw_panel(dfig, ticker, cdf, interval, log)
          except Exception as e:
              st.error(f"Δεν ήταν δυνατή η δημιουργία του διαγράμματος: {e}")
          msym = ticker.upper().removesuffix(".AT")
          ms = pd.DataFrame({"<TICKER>": msym, "<PER>": "D", "<DTYYYYMMDD>": df.index.strftime("%Y%m%d"),
                             "<OPEN>": df.Open.round(4), "<HIGH>": df.High.round(4), "<LOW>": df.Low.round(4),
                             "<CLOSE>": df.Close.round(4), "<VOL>": df.Volume.fillna(0).astype("int64")})
          with st.expander("Λήψη τιμών σε αρχείο Metastock (για Metastock, AmiBroker κ.ά.)", icon=":material/download:"):
            prev_ = pd.DataFrame({"Σύμβολο": msym, "Ημερομηνία": df.index.strftime("%d/%m/%Y"),
                                  "Άνοιγμα": df.Open, "Υψηλό": df.High, "Χαμηλό": df.Low, "Κλείσιμο": df.Close,
                                  "Όγκος": df.Volume.fillna(0)}).tail(10)[::-1]
            st.dataframe(prev_.style.format({c: design.num for c in ("Άνοιγμα", "Υψηλό", "Χαμηλό", "Κλείσιμο")}
                                            | {"Όγκος": lambda v: design.num(v, 0)}),
                         hide_index=True, width="stretch")
            st.caption(f"Οι 10 πιο πρόσφατες από {design.num(len(ms), 0)} συνεδριάσεις ({df.index[0]:%d/%m/%Y} έως "
                       f"{df.index[-1]:%d/%m/%Y}). Το αρχείο έχει τις στήλες στη διεθνή μορφή που διαβάζει το Metastock "
                       "(<TICKER>, <DTYYYYMMDD>, <OPEN>…).")
            st.download_button(f"Λήψη αρχείου {msym}.txt", ms.to_csv(index=False).encode(),
                               f"{msym}.txt", "text/plain", key="ms_dl", type="primary", icon=":material/download:")
    # για την αποθήκευση ανάλυσης στο χαρτοφυλάκιο κρατάμε ένα στατικό διάγραμμα με την πρόγνωση
    fig = PL.pro_chart(df, ticker, window=ANN)
    drawchart.apply(fig, db.get_drawings(user["id"], ticker))     # η αποθηκευμένη ανάλυση κρατάει και τα σχέδια


# ------------------------- αποθήκευση (κουμπί δίπλα στην τιμή) -------------------------
_sp = st.session_state.get("_shown_px")
save_px = float(_sp[1]) if _sp and _sp[0] == ticker else float(last.Close)
with save_slot, st.popover("Αποθήκευση ανάλυσης", icon=":material/bookmark_add:", type="primary"):
    _fm = {f["id"]: f["path"] for f in db.list_folders(user["id"])}
    with st.form("save", clear_on_submit=True, border=False):
        st.caption(f"Κρατά τον {ticker} με τα σχέδιά σου και την τιμή {design.num(save_px)} σε φάκελο "
                   "της επιλογής σου.")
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
                         data_date=data_date, price=save_px, score=0, decision=design.num(save_px),
                         verdicts=[], backtest={}, figure_json=fig.to_json(), note=note, folder_id=folder)
        st.success(f"Η ανάλυση του {ticker} αποθηκεύτηκε, μαζί με τα σχέδιά σου.")
        st.page_link("views/portfolio.py", label="Άνοιγμα αποθηκευμένων αναλύσεων", icon=":material/folder_special:")

uistate.persist("analyze")
