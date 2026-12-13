"""Εμφάνιση: γραμματοσειρά, χρώματα και τα λίγα «δικά μας» στοιχεία (αναζήτηση, κινήσεις αγοράς, κεφαλίδα μετοχής).

Χρώματα
    INK     #0F1B2D  κείμενο
    NAVY    #0B1430  πλαϊνή στήλη (σκούρα)
    PAPER   #FFFFFF  φόντο
    MIST    #F4F6FA  επιφάνειες
    LINE    #E3E7EF  γραμμές
    AEGEAN  #2346D8  κουμπιά, επιλογές, σύνδεσμοι
    RISE    #0E9F6E  άνοδος (μόνο για τιμές)
    FALL    #E0464E  πτώση  (μόνο για τιμές)
Γραμματοσειρά: Commissioner (Google Fonts, πλήρη ελληνικά), ψηφία ίσου πλάτους για τις τιμές.
"""
import html

import streamlit as st

BRAND = "StockBot"
INK, MIST, LINE, AEGEAN, RISE, FALL = "#0F1B2D", "#F4F6FA", "#E3E7EF", "#2346D8", "#0E9F6E", "#E0464E"
NAVY, SKY = "#0B1430", "#7C9CFF"     # πλαϊνή στήλη

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Commissioner:wght@400;500;600;700;800&display=swap');

html, body, .stApp, [data-testid="stSidebar"], button, input, textarea, select,
[data-testid="stMarkdownContainer"], [data-testid="stMetricValue"], .stTabs [role="tab"] p {{
  font-family: 'Commissioner', system-ui, -apple-system, 'Segoe UI', sans-serif !important;
}}
.stApp {{ color: {INK}; }}
[data-testid="stMetricValue"], [data-testid="stMetricDelta"], .sb-num, [data-testid="stDataFrame"] {{
  font-variant-numeric: tabular-nums;
}}
/* λιγότερος θόρυβος από το Streamlit */
[data-testid="InputInstructions"] {{ display: none !important; }}
[data-testid="stMetricValue"] {{ font-weight: 700; letter-spacing: -0.02em; }}
[data-testid="stMetricLabel"] p {{ color: #5B6577; font-weight: 500; }}
/* κρύβουμε μενού/deploy του Streamlit, αλλά ΟΧΙ όλη τη γραμμή: εκεί είναι και το κουμπί που ανοίγει το μενού στο κινητό */
[data-testid="stDecoration"], #MainMenu, [data-testid="stMainMenu"], [data-testid="stAppDeployButton"],
[data-testid="stToolbarActions"], footer {{ display: none !important; }}
[data-testid="stExpandSidebarButton"] {{ background: #fff !important; border: 1px solid {LINE} !important;
  border-radius: 10px; color: {INK} !important; }}
[data-testid="stExpandSidebarButton"] * {{ color: {INK} !important; fill: {INK}; }}
header[data-testid="stHeader"] {{ background: transparent; pointer-events: none; }}
/* η διάφανη κεφαλίδα του Streamlit δεν πρέπει να «τρώει» τα κλικ (στο κινητό κάλυπτε τις καρτέλες Σύνδεση/Εγγραφή) */
header[data-testid="stHeader"] button, header[data-testid="stHeader"] a,
header[data-testid="stHeader"] [data-testid="stToolbar"] {{ pointer-events: auto; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}

h1 {{ font-weight: 800 !important; letter-spacing: -0.025em; color: {INK}; }}
h2, h3, h4 {{ font-weight: 700 !important; letter-spacing: -0.015em; color: {INK}; }}

/* πλαϊνή στήλη: σκούρα «κονσόλα», ώστε το διάγραμμα να είναι το φωτεινό σημείο της σελίδας */
[data-testid="stSidebar"] {{ background: {NAVY}; border-right: 0; }}
[data-testid="stSidebar"] * {{ color: #C9D3E6; }}
[data-testid="stSidebar"] strong, [data-testid="stSidebar"] b {{ color: #fff; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,.10) !important; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color: #8592AD !important; }}
[data-testid="stSidebar"] a[href^="mailto"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] a {{ color: #8592AD !important; }}
[data-testid="stSidebarNav"] a {{ border-radius: 9px; padding: .45rem .7rem; }}
[data-testid="stSidebarNav"] a:hover {{ background: rgba(255,255,255,.06); }}
[data-testid="stSidebarNav"] a span {{ color: #C9D3E6 !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: rgba(120,150,255,.16); box-shadow: inset 3px 0 0 {SKY}; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: #fff !important; font-weight: 600; }}
[data-testid="stSidebar"] [data-baseweb="input"], [data-testid="stSidebar"] [data-baseweb="base-input"],
[data-testid="stSidebar"] input {{ background: rgba(255,255,255,.06) !important; border-color: rgba(255,255,255,.14) !important;
  color: #fff !important; }}
[data-testid="stSidebar"] input::placeholder {{ color: #7D8AA6 !important; }}
[data-testid="stSidebar"] .stButton > button, [data-testid="stSidebar"] .stFormSubmitButton > button {{
  background: transparent; border: 1px solid rgba(255,255,255,.16); color: #E6ECF7; }}
[data-testid="stSidebar"] .stButton > button:hover, [data-testid="stSidebar"] .stFormSubmitButton > button:hover {{
  border-color: {SKY}; color: #fff; background: rgba(255,255,255,.04); }}
[data-testid="stSidebarCollapseButton"] svg, [data-testid="stSidebarHeader"] svg {{ color: #C9D3E6 !important; }}
.sb-user {{ display: flex; align-items: center; gap: .7rem; margin: .2rem 0 .7rem; }}
.sb-user__av {{ width: 36px; height: 36px; border-radius: 50%; background: {AEGEAN}; color: #fff !important;
  display: flex; align-items: center; justify-content: center; font-weight: 700; flex: none; }}
.sb-user__name {{ color: #fff !important; font-weight: 600; line-height: 1.2; }}
.sb-user__mail {{ color: #8592AD !important; font-size: .8rem; overflow: hidden; text-overflow: ellipsis; }}

/* κουμπιά και πεδία */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
  border-radius: 10px; font-weight: 600; border-color: {LINE};
}}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {{ background: {AEGEAN}; border-color: {AEGEAN}; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
  background: #1A37B4; border-color: #1A37B4; }}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{ border-radius: 10px !important; }}
/* το μπλε της σελίδας ακόμα κι αν λείπει το .streamlit/config.toml (αλλιώς το Streamlit βάζει κόκκινο) */
button[kind="primary"], button[kind="primaryFormSubmit"] {{ background: {AEGEAN} !important; border-color: {AEGEAN} !important;
  color: #fff !important; }}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {{ background: #1A37B4 !important; border-color: #1A37B4 !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs .react-aria-SelectionIndicator {{ background-color: {AEGEAN} !important; }}
[data-testid="stTab"][aria-selected="true"], [data-testid="stTab"][aria-selected="true"] p {{ color: {AEGEAN} !important; }}
[data-baseweb="tag"], [data-testid="stMultiSelectTagsContainer"] > span > span {{ background-color: {AEGEAN} !important; }}
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stNumberInputContainer"]:focus-within {{
  border-color: {AEGEAN} !important; }}
[data-testid="stBaseButton-segmented_controlActive"], [data-testid="stBaseButton-pillsActive"],
button[data-variant][aria-checked="true"] {{
  border-color: {AEGEAN} !important; color: {AEGEAN} !important; background: #EEF2FF !important; }}
[data-testid="stBaseButton-segmented_controlActive"] p, [data-testid="stBaseButton-pillsActive"] p,
button[data-variant][aria-checked="true"] p {{ color: {AEGEAN} !important; }}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"] {{ background: rgba(255,255,255,.06) !important;
  border-color: rgba(255,255,255,.14) !important; }}
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within, [data-baseweb="textarea"]:focus-within {{
  border-color: {AEGEAN} !important; }}
[data-baseweb="checkbox"] input:checked + div, [data-testid="stCheckbox"] [aria-checked="true"] > span:first-child {{
  background-color: {AEGEAN} !important; border-color: {AEGEAN} !important; }}
a {{ color: {AEGEAN}; }}
:focus-visible {{ outline: 2px solid {AEGEAN} !important; outline-offset: 2px; }}

/* καρτέλες όπως στο Capital: υπογράμμιση στο μπλε */
.stTabs [data-baseweb="tab-list"] {{ gap: .25rem; border-bottom: 1px solid {LINE}; }}
.stTabs [role="tab"] {{ padding: .55rem .9rem; border-radius: 8px 8px 0 0; }}
.stTabs [role="tab"] p {{ font-weight: 600; font-size: .95rem; color: #5B6577; }}
.stTabs [role="tab"][aria-selected="true"] p {{ color: {AEGEAN}; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {AEGEAN}; height: 3px; }}

/* pills (γρήγορες επιλογές) */
[data-testid="stPills"] button {{ border-radius: 999px; font-weight: 600; }}

/* ---------- αναζήτηση (αρχική) ---------- */
.sb-hero h1 {{ font-size: clamp(2rem, 4.2vw, 3.1rem); line-height: 1.05; margin: 0 0 .35rem; padding: 0; }}
.sb-hero p {{ color: #5B6577; font-size: 1.05rem; margin: 0 0 1.1rem; max-width: 62ch; }}
.st-key-q_input input {{ font-size: 1.3rem !important; padding: 1rem 1.1rem !important; font-weight: 500;
  background: #fff !important; }}
.st-key-q_input div[data-baseweb="input"], .st-key-q_input div[data-baseweb="base-input"] {{
  background: #fff !important; }}
.st-key-q_input div[data-baseweb="input"] {{ border: 2px solid {INK} !important; border-radius: 12px !important;
  box-shadow: 0 5px 0 {INK} !important; }}
.st-key-q_input div[data-baseweb="input"]:focus-within {{ border-color: {AEGEAN} !important;
  box-shadow: 0 5px 0 {AEGEAN} !important; }}

/* κεφαλίδα μετοχής */
.sb-quote {{ display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 1rem 2rem;
  padding: 1.1rem 0 1rem; border-bottom: 1px solid {LINE}; margin-bottom: .4rem; }}
.sb-quote__sym {{ font-size: clamp(2rem, 4vw, 2.8rem); font-weight: 800; letter-spacing: -0.03em; line-height: 1; }}
.sb-quote__name {{ font-size: 1.05rem; color: #3B4658; margin-top: .35rem; }}
.sb-quote__meta {{ font-size: .85rem; color: #7A8496; margin-top: .25rem; }}
.sb-quote__px {{ text-align: right; }}
.sb-quote__last {{ font-size: clamp(1.9rem, 3.6vw, 2.6rem); font-weight: 700; letter-spacing: -0.02em; line-height: 1;
  font-variant-numeric: tabular-nums; }}
.sb-chip {{ display: inline-block; margin-top: .45rem; padding: .2rem .6rem; border-radius: 999px; font-weight: 700;
  font-size: .95rem; font-variant-numeric: tabular-nums; }}
.sb-chip.up {{ background: #E3F6EF; color: {RISE}; }}
.sb-chip.dn {{ background: #FDE8E9; color: {FALL}; }}
.sb-chip.flat {{ background: {MIST}; color: #5B6577; }}
.sb-quote__when {{ font-size: .8rem; color: #7A8496; margin-top: .35rem; }}

/* σύνδεση */
.sb-login h1 {{ font-size: clamp(2.1rem, 4.5vw, 3.3rem); line-height: 1.04; margin: .6rem 0 .8rem; padding: 0; }}
.sb-login p {{ color: #3B4658; font-size: 1.08rem; max-width: 46ch; }}

/* κεφαλίδα μετοχής: στοιχεία ημέρας και εύρος 52 εβδομάδων */
.sb-stats {{ display: flex; flex-wrap: wrap; gap: .4rem 2.2rem; margin-top: 1rem; }}
.sb-stat {{ min-width: 92px; }}
.sb-stat span {{ display: block; font-size: .78rem; color: #7A8496; }}
.sb-stat b {{ font-size: 1.02rem; font-weight: 600; color: {INK}; font-variant-numeric: tabular-nums; }}
.sb-range {{ flex: 1 1 260px; max-width: 380px; }}
.sb-range__bar {{ position: relative; height: 6px; border-radius: 3px; margin: .55rem 0 .3rem;
  background: linear-gradient(90deg, {FALL}33, #E9EDF4 50%, {RISE}33); }}
.sb-range__dot {{ position: absolute; top: 50%; width: 14px; height: 14px; border-radius: 50%; background: {INK};
  border: 3px solid #fff; box-shadow: 0 0 0 1px {INK}; transform: translate(-50%, -50%); }}
.sb-range__ends {{ display: flex; justify-content: space-between; font-size: .8rem; color: #3B4658;
  font-variant-numeric: tabular-nums; }}

/* αρχική: πίνακας με τις μεγαλύτερες κινήσεις */
.sb-board-h {{ font-weight: 700; font-size: .95rem; margin: 1.6rem 0 .4rem; display: flex; align-items: center; gap: .45rem; }}
.sb-board-h i {{ width: 9px; height: 9px; border-radius: 2px; display: inline-block; }}
[class*="st-key-mv_"] button {{ justify-content: flex-start !important; border: 0 !important; border-bottom: 1px solid {LINE} !important;
  border-radius: 0 !important; background: transparent !important; padding: .55rem .2rem !important; min-height: 0 !important; }}
[class*="st-key-mv_"] button:hover {{ background: {MIST} !important; }}
[class*="st-key-mv_"] button > div, [class*="st-key-mv_"] button [data-testid="stMarkdownContainer"] {{
  justify-content: flex-start !important; text-align: left !important; width: 100%; }}
[class*="st-key-mv_"] button p {{ font-variant-numeric: tabular-nums; font-weight: 500; text-align: left; }}

/* σύνδεση: εικονογράφηση διαγράμματος με Fibonacci */
.sb-art {{ margin: 1.4rem 0 0; border: 1px solid {LINE}; border-radius: 16px; background: #fff; overflow: hidden; }}
.sb-art img {{ display: block; width: 100%; height: auto; }}
.sb-login .sb-feats {{ display: flex; flex-wrap: wrap; gap: .5rem 1.4rem; margin-top: 1rem; font-size: .92rem; color: #3B4658; }}
.sb-login .sb-feats b {{ color: {INK}; }}
[data-testid="stForm"] {{ border-radius: 14px; }}

@media (max-width: 640px) {{
  .block-container {{ padding-top: 3.8rem; }}
  .sb-quote__px {{ text-align: left; }}
}}
</style>
"""

_LOGO = f"""<svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
<rect width="28" height="28" rx="7" fill="{INK}"/>
<path d="M5 19 L11 13 L15 16 L23 8" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"
 stroke-linejoin="round"/><circle cx="23" cy="8" r="2.4" fill="{AEGEAN}" stroke="#fff" stroke-width="1.2"/></svg>"""


def num(x, d: int = 2) -> str:
    """Ελληνική μορφή αριθμού: 1.234,56"""
    if x is None or x != x:
        return "–"
    return f"{x:,.{d}f}".replace(",", "\u2009").replace(".", ",").replace("\u2009", ".")


def pct(x, d: int = 2) -> str:
    """Ελληνικό ποσοστό με πρόσημο: +1,35%"""
    if x is None or x != x:
        return "–"
    return ("+" if x > 0 else "") + num(x * 100, d) + "%"


def apply():
    """Φορτώνει γραμματοσειρά και στυλ (μία φορά σε κάθε σελίδα)."""
    st.html(_CSS)


def hero(title: str, subtitle: str):
    st.html(f'<div class="sb-hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>')


def quote(symbol: str, name: str, meta: str, last: float, change: float, when: str,
          stats: list | None = None, rng: tuple | None = None):
    """Κεφαλίδα μετοχής. stats = [(ετικέτα, κείμενο)], rng = (χαμηλό 52 εβδ., υψηλό 52 εβδ.)."""
    cls = "up" if change > 0.0005 else "dn" if change < -0.0005 else "flat"
    arrow = "▲" if change > 0 else "▼" if change < 0 else "•"
    cells = "".join(f'<div class="sb-stat"><span>{html.escape(k)}</span><b>{html.escape(v)}</b></div>'
                    for k, v in (stats or []))
    if rng and rng[1] > rng[0]:
        pos = min(max((last - rng[0]) / (rng[1] - rng[0]), 0), 1) * 100
        cells += (f'<div class="sb-stat sb-range"><span>Εύρος 52 εβδομάδων</span>'
                  f'<div class="sb-range__bar"><div class="sb-range__dot" style="left:{pos:.1f}%"></div></div>'
                  f'<div class="sb-range__ends"><span>{num(rng[0])}</span><span>{num(rng[1])}</span></div></div>')
    st.html(f"""<div class="sb-quote">
  <div><div class="sb-quote__sym">{html.escape(symbol)}</div>
    <div class="sb-quote__name">{html.escape(name)}</div>
    <div class="sb-quote__meta">{html.escape(meta)}</div></div>
  <div class="sb-quote__px"><div class="sb-quote__last">{num(last)}</div>
    <span class="sb-chip {cls}">{arrow} {pct(change)}</span>
    <div class="sb-quote__when">{html.escape(when)}</div></div>
  {f'<div class="sb-stats" style="flex-basis:100%">{cells}</div>' if cells else ''}
</div>""")


def user_card(name: str, email: str):
    st.html(f'<div class="sb-user"><div class="sb-user__av">{html.escape((name or "?")[:1].upper())}</div>'
            f'<div style="min-width:0"><div class="sb-user__name">{html.escape(name)}</div>'
            f'<div class="sb-user__mail">{html.escape(email)}</div></div></div>')


def board_head(title: str, color: str):
    st.html(f'<div class="sb-board-h"><i style="background:{color}"></i>{html.escape(title)}</div>')


def _art() -> str:
    """Εικονογράφηση: κεριά με γραμμή τάσης και επίπεδα Fibonacci, όπως τα σχεδιάζει ο χρήστης."""
    import random
    rnd = random.Random(7)
    W, H, n = 560, 250, 44
    px, out = 30.0, []
    for i in range(n):
        drift = -0.55 if i < 16 else 0.75 if i < 34 else -0.25
        o = px
        c = o + drift + rnd.uniform(-1.3, 1.3)
        h, lo = max(o, c) + rnd.uniform(0.2, 1.1), min(o, c) - rnd.uniform(0.2, 1.1)
        out.append((o, h, lo, c))
        px = c
    lo_all, hi_all = min(x[2] for x in out), max(x[1] for x in out)
    y = lambda v: 20 + (hi_all - v) / (hi_all - lo_all) * (H - 40)
    step = (W - 90) / n
    g = []
    for i, (o, h, lo, c) in enumerate(out):
        x = 14 + i * step + step / 2
        col = RISE if c >= o else FALL
        g.append(f'<line x1="{x:.1f}" y1="{y(h):.1f}" x2="{x:.1f}" y2="{y(lo):.1f}" stroke="{col}" stroke-width="1.2"/>')
        top, bot = y(max(o, c)), y(min(o, c))
        g.append(f'<rect x="{x - step * .32:.1f}" y="{top:.1f}" width="{step * .64:.1f}" height="{max(bot - top, 1.2):.1f}" '
                 f'fill="{col}" rx="1"/>')
    i_lo = min(range(n), key=lambda i: out[i][2]); i_hi = max(range(n), key=lambda i: out[i][1])
    a, b = out[i_lo][2], out[i_hi][1]
    fib = []
    for lv, c in ((0, "#787B86"), (0.236, "#F23645"), (0.382, "#FF9800"), (0.5, "#4CAF50"), (0.618, "#089981"), (1, "#787B86")):
        v = b - (b - a) * lv
        fib.append(f'<line x1="{14 + i_lo * step:.1f}" x2="{W - 76}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{c}" '
                   f'stroke-width="1" stroke-dasharray="{"0" if lv in (0, 1) else "4 3"}"/>'
                   f'<text x="{W - 72}" y="{y(v) + 4:.1f}" font-size="10.5" fill="{c}" font-weight="600">'
                   f'{str(lv).replace(".", ",")} · {num(v)}</text>')
    x0, x1 = 14 + 2 * step, 14 + i_lo * step + step / 2
    trend = (f'<line x1="{x0:.1f}" y1="{y(out[2][1]) - 4:.1f}" x2="{x1 + 6 * step:.1f}" '
             f'y2="{y(out[2][1]) + (y(out[i_lo][1]) - y(out[2][1])) * (1 + 6 * step / max(x1 - x0, 1)) - 4:.1f}" '
             f'stroke="{AEGEAN}" stroke-width="2.2" stroke-linecap="round"/>')
    note = (f'<g transform="translate({14 + i_lo * step - 10:.1f},{y(a) + 14:.1f})"><rect width="104" height="22" rx="6" '
            f'fill="{INK}"/><text x="9" y="15" font-size="11.5" fill="#fff" font-weight="600">Στήριξη {num(a)}</text></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
            f'viewBox="0 0 {W} {H + 30}">'
            f'<g stroke="#EEF1F6">' + "".join(f'<line x1="0" x2="{W}" y1="{k}" y2="{k}"/>' for k in range(20, H, 46)) +
            f'</g>{"".join(fib)}{"".join(g)}{trend}{note}</svg>')


def _b64(svg: str) -> str:
    import base64
    return base64.b64encode(svg.encode()).decode()


def login_intro():
    from pathlib import Path
    st.image(str(Path(__file__).parent / "assets" / "logo.svg"), width=170)
    st.html(f"""<div class="sb-login">
  <h1>Η τεχνική ανάλυση που κάνεις, σωσμένη εκεί που την άφησες.</h1>
  <p>Ψάξε οποιαδήποτε μετοχή του Χρηματιστηρίου Αθηνών ή του εξωτερικού, σχεδίασε γραμμές τάσης και Fibonacci
  πάνω στο διάγραμμα και βρες τα σχέδιά σου ξανά από όποια συσκευή θέλεις.</p>
  <div class="sb-art"><img alt="Διάγραμμα με γραμμή τάσης και επίπεδα Fibonacci" src="data:image/svg+xml;base64,{_b64(_art())}"></div>
  <div class="sb-feats"><span><b>Όλες οι μετοχές</b> του ΧΑ</span><span><b>30+ εργαλεία</b> σχεδίασης</span>
  <span><b>26 δείκτες</b></span><span><b>Αποθήκευση</b> σε φακέλους</span></div>
</div>""")
