"""Εμφάνιση: γραμματοσειρά, χρώματα και τα λίγα «δικά μας» στοιχεία (αναζήτηση, ταινία τιμών, κεφαλίδα μετοχής).

Χρώματα
    INK     #0F1B2D  κείμενο
    PAPER   #FFFFFF  φόντο
    MIST    #F4F6FA  πλαϊνή στήλη, επιφάνειες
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
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; max-width: 1280px; }}

h1 {{ font-weight: 800 !important; letter-spacing: -0.025em; color: {INK}; }}
h2, h3, h4 {{ font-weight: 700 !important; letter-spacing: -0.015em; color: {INK}; }}

/* πλαϊνή στήλη */
[data-testid="stSidebar"] {{ background: {MIST}; border-right: 1px solid {LINE}; }}
[data-testid="stSidebarNav"] a {{ border-radius: 8px; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: #fff; box-shadow: inset 3px 0 0 {AEGEAN}; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: {AEGEAN} !important; font-weight: 600; }}
.sb-brand {{ display: flex; align-items: center; gap: .55rem; font-weight: 800; font-size: 1.25rem;
  letter-spacing: -0.02em; color: {INK}; margin: .2rem 0 1rem; }}
.sb-brand svg {{ flex: none; }}

/* κουμπιά και πεδία */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
  border-radius: 10px; font-weight: 600; border-color: {LINE};
}}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {{ background: {AEGEAN}; border-color: {AEGEAN}; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
  background: #1A37B4; border-color: #1A37B4; }}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{ border-radius: 10px !important; }}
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

/* ταινία τιμών */
.sb-tape {{ position: relative; overflow: hidden; border-top: 1px solid {INK}; border-bottom: 1px solid {INK};
  margin: 1.6rem 0 1.2rem; background: #fff; }}
.sb-tape__track {{ display: inline-flex; white-space: nowrap; animation: sb-roll 70s linear infinite; }}
.sb-tape:hover .sb-tape__track {{ animation-play-state: paused; }}
.sb-tape__item {{ display: inline-flex; gap: .45rem; align-items: baseline; padding: .55rem 1.1rem;
  border-right: 1px solid {LINE}; font-size: .92rem; }}
.sb-tape__sym {{ font-weight: 700; color: {INK}; }}
.sb-tape__px {{ color: #3B4658; }}
.sb-up {{ color: {RISE}; font-weight: 600; }}
.sb-dn {{ color: {FALL}; font-weight: 600; }}
.sb-flat {{ color: #8A93A3; font-weight: 600; }}
@keyframes sb-roll {{ from {{ transform: translateX(0); }} to {{ transform: translateX(-50%); }} }}
@media (prefers-reduced-motion: reduce) {{ .sb-tape__track {{ animation: none; }} .sb-tape {{ overflow-x: auto; }} }}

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
.sb-login ul {{ list-style: none; padding: 0; margin: 1.2rem 0 0; }}
.sb-login li {{ padding: .55rem 0; border-top: 1px solid {LINE}; color: {INK}; font-weight: 500; }}
.sb-login li b {{ color: {AEGEAN}; }}

@media (max-width: 640px) {{
  .block-container {{ padding-top: 1.2rem; }}
  .sb-quote__px {{ text-align: left; }}
}}
</style>
"""

_LOGO = f"""<svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
<rect width="28" height="28" rx="7" fill="{INK}"/>
<path d="M5 19 L11 13 L15 16 L23 8" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"
 stroke-linejoin="round"/><circle cx="23" cy="8" r="2.4" fill="{AEGEAN}" stroke="#fff" stroke-width="1.2"/></svg>"""


def apply():
    """Φορτώνει γραμματοσειρά και στυλ (μία φορά σε κάθε σελίδα)."""
    st.html(_CSS)


def hero(title: str, subtitle: str):
    st.html(f'<div class="sb-hero"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>')


def _cls(v: float) -> str:
    return "sb-up" if v > 0.0005 else "sb-dn" if v < -0.0005 else "sb-flat"


def tape(rows):
    """Ταινία τιμών: rows = [(σύμβολο, τιμή, μεταβολή ως κλάσμα)]. Κυλάει αργά· σταματά με το ποντίκι."""
    rows = [r for r in rows if r[1] == r[1] and r[2] == r[2]]
    if not rows:
        return
    items = "".join(
        f'<span class="sb-tape__item"><span class="sb-tape__sym">{html.escape(s)}</span>'
        f'<span class="sb-tape__px">{p:,.2f}</span><span class="{_cls(c)}">{"▲" if c > 0 else "▼" if c < 0 else "•"} '
        f'{c:+.2%}</span></span>' for s, p, c in rows)
    st.html(f'<div class="sb-tape" role="marquee" aria-label="Κινήσεις μετοχών Χρηματιστηρίου Αθηνών">'
            f'<div class="sb-tape__track">{items}{items}</div></div>')


def quote(symbol: str, name: str, meta: str, last: float, change: float, when: str):
    cls = "up" if change > 0.0005 else "dn" if change < -0.0005 else "flat"
    arrow = "▲" if change > 0 else "▼" if change < 0 else "•"
    st.html(f"""<div class="sb-quote">
  <div><div class="sb-quote__sym">{html.escape(symbol)}</div>
    <div class="sb-quote__name">{html.escape(name)}</div>
    <div class="sb-quote__meta">{html.escape(meta)}</div></div>
  <div class="sb-quote__px"><div class="sb-quote__last">{last:,.2f}</div>
    <span class="sb-chip {cls}">{arrow} {change:+.2%}</span>
    <div class="sb-quote__when">{html.escape(when)}</div></div>
</div>""")


def login_intro():
    from pathlib import Path
    st.image(str(Path(__file__).parent / "assets" / "logo.svg"), width=170)
    st.html("""<div class="sb-login">
  <h1>Η τεχνική ανάλυση που κάνεις, σωσμένη εκεί που την άφησες.</h1>
  <p>Ψάξε οποιαδήποτε μετοχή του Χρηματιστηρίου Αθηνών ή του εξωτερικού, σχεδίασε πάνω στο διάγραμμα
  και βρες τα σχέδιά σου ξανά από όποια συσκευή θέλεις.</p>
  <ul>
    <li><b>Όλες οι μετοχές</b> του Χρηματιστηρίου Αθηνών, με ελληνικά ονόματα</li>
    <li><b>Διάγραμμα TradingView</b> και δικό σου διάγραμμα με γραμμές, ζώνες και σημειώσεις</li>
    <li><b>Φάκελοι</b> για τις αναλύσεις σου και λήψη σε Excel, Metastock, εικόνα</li>
  </ul>
</div>""")
