"""🇬🇷 Χρηματιστήριο Αθηνών: όλη η αγορά σε μία σελίδα."""
from datetime import datetime

import pandas as pd
import streamlit as st

import athex as X
import db
import legal
import market as M
import news
import plotting
import uistate

user = st.session_state.user
st.title("🇬🇷 Χρηματιστήριο Αθηνών")

uistate.bind("athex", {"ax_auto": (True, None), "ax_sort": ("Κεφαλαιοποίηση", None), "ax_sector": ("Όλοι", None)})


# ------------------------------ δεδομένα (με cache) ------------------------------
@st.cache_data(ttl=60, show_spinner=False)
def stocks():
    try:
        df = X.all_stocks()
    except Exception:
        df = pd.DataFrame()
    return df, datetime.now(X.TZ)


@st.cache_data(ttl=60, show_spinner=False)
def indices():
    data = M.download([s for s, _ in X.INDICES], "3mo")
    return M.quote_table(data, dict(X.INDICES))


@st.cache_data(ttl=600, show_spinner=False)
def feed(kind: str):
    items = X.fetch(kind)
    try:                                            # τα ελληνικά ονόματα «μαθαίνονται» από τις ανακοινώσεις
        db.save_athex_names(X.names_from(items))
    except Exception:
        pass
    return items


@st.cache_data(ttl=600, show_spinner=False)
def greek_news():
    return news.fetch("🇬🇷 Ελλάδα", limit=80)


@st.cache_data(ttl=3600, show_spinner=False)
def gr_names():
    try:
        return db.get_athex_names()
    except Exception:
        return {}


def open_analysis(sym: str):
    st.session_state.open_ticker = sym
    st.switch_page("views/analyze.py")


def color(v):
    return f"color: {'#1a9850' if v > 0 else '#d73027' if v < 0 else '#777777'}"


COLS = {"Τιμή": st.column_config.NumberColumn(format="%.3f"),
        "Μεταβολή %": st.column_config.NumberColumn(format="percent"),
        "Κεφαλαιοποίηση": st.column_config.NumberColumn("Κεφαλαιοπ. (€)", format="compact"),
        "Τζίρος": st.column_config.NumberColumn("Τζίρος (€)", format="compact"),
        "Όγκος": st.column_config.NumberColumn(format="compact"),
        "P/E": st.column_config.NumberColumn(format="%.1f"),
        "Μερ. απόδοση": st.column_config.NumberColumn(format="percent")}


def clickable(df: pd.DataFrame, cols: list, key: str, height="auto"):
    if df.empty:
        st.info("Δεν υπάρχουν στοιχεία αυτή τη στιγμή.")
        return
    show = df[cols].style.map(color, subset=[c for c in ["Μεταβολή %"] if c in cols])
    ev = st.dataframe(show, hide_index=True, width="stretch", column_config=COLS, key=key, height=height,
                      on_select="rerun", selection_mode="single-row")
    if ev and ev.selection.rows:
        open_analysis(df.iloc[ev.selection.rows[0]]["Σύμβολο"])


def item_list(items: list[dict], key: str, n: int = 40):
    if not items:
        st.info("Δεν βρέθηκαν ανακοινώσεις αυτή τη στιγμή.")
        return
    for i in items[:n]:
        when = i["when"].strftime("%d/%m %H:%M") if pd.notna(i.get("when")) else ""
        sym = i.get("symbol") or ""
        with st.container(border=True):
            a, b = st.columns([5, 1])
            a.markdown(f"**[{i['title']}]({i['url']})**  \n"
                       f"<span style='color:#777'>{when} · {i.get('company', '')}"
                       f"{' · `' + sym.removesuffix('.AT') + '`' if sym else ''}</span>", unsafe_allow_html=True)
            if i.get("text"):
                a.caption(i["text"])
            if i.get("pdf"):
                a.markdown(f"[📄 Έγγραφο (PDF)]({i['pdf']})")
            if sym and b.button("Ανάλυση", key=f"{key}_{sym}_{i['url'][-24:]}_{when}", width="stretch"):
                open_analysis(sym)


# ------------------------------ κατάσταση αγοράς ------------------------------
stt = X.status()
(st.success if stt["open"] else st.info)(f"**{'🟢' if stt['open'] else '⚪'} {stt['text']}**  ·  "
                                        f"Συνεδρίαση {X.OPEN:%H:%M}–{X.CLOSE:%H:%M} (ώρα Ελλάδας)")
auto = st.toggle("🔄 Αυτόματη ανανέωση κάθε λεπτό (όσο είναι ανοιχτή η σελίδα)", key="ax_auto")

tab_mkt, tab_all, tab_ann, tab_div, tab_cal, tab_news = st.tabs(
    ["📊 Αγορά", "📋 Όλες οι μετοχές", "📢 Ανακοινώσεις", "💶 Μερίσματα & εταιρικές πράξεις",
     "📅 Αργίες & ώρες", "📰 Ειδήσεις εταιρειών"])


@st.fragment(run_every=60 if auto else None)
def market_tab():
    df, at = stocks()
    st.caption(f"Τιμές από Yahoo Finance με **καθυστέρηση {X.DELAY_MIN} λεπτών** από το χρηματιστήριο · "
               f"τελευταία ανάκτηση {at:%H:%M} · ανανέωση κάθε λεπτό.")
    # δείκτες
    try:
        q = indices()
        cols = st.columns(max(len(q), 1))
        for col, (_, r) in zip(cols, q.iterrows()):
            col.metric(r["Όνομα"], f"{r['Τιμή']:,.2f}", f"{r['Μεταβολή %']:+.2%}", chart_data=r["Τελ. 30 ημέρες"],
                       chart_type="area", border=True)
    except Exception:
        st.warning("Οι δείκτες δεν είναι διαθέσιμοι αυτή τη στιγμή.")
    if df.empty:
        st.warning("Δεν ήταν δυνατή η λήψη της λίστας μετοχών αυτή τη στιγμή. Δοκίμασε σε λίγο.")
        return
    d = df.dropna(subset=["Τιμή"]).copy()
    d["Τζίρος"] = d["Τιμή"] * d["Όγκος"].fillna(0)
    up, down = int((d["Μεταβολή %"] > 0).sum()), int((d["Μεταβολή %"] < 0).sum())
    same = len(d) - up - down
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Μετοχές", len(d), border=True)
    b2.metric("🟢 Άνοδος", up, border=True)
    b3.metric("🔴 Πτώση", down, border=True)
    b4.metric("⚪ Αμετάβλητες", same, border=True)
    st.markdown("**Χάρτης αγοράς** (μέγεθος = τζίρος ημέρας, χρώμα = μεταβολή)")
    top = d.nlargest(60, "Τζίρος")
    if top["Τζίρος"].sum() > 0:
        st.plotly_chart(plotting.sparkline_heatmap(top), width="stretch", config={"displaylogo": False})
    c1, c2, c3 = st.columns(3)
    for col, (title, part) in zip((c1, c2, c3), [("🟢 Κερδισμένες", d.nlargest(10, "Μεταβολή %")),
                                                 ("🔴 Χαμένες", d.nsmallest(10, "Μεταβολή %")),
                                                 ("🔥 Μεγαλύτερος τζίρος", d.nlargest(10, "Τζίρος"))]):
        with col:
            st.markdown(f"**{title}**")
            clickable(part.reset_index(drop=True), ["Σύμβολο", "Τιμή", "Μεταβολή %"], key=f"ax_mv_{title}")
    # κλάδοι
    sec = d[d["Κλάδος"].astype(str) != ""]
    if len(sec):
        w = sec["Κεφαλαιοποίηση"].fillna(0).clip(lower=1)
        g = (sec.assign(w=w, wc=w * sec["Μεταβολή %"]).groupby("Κλάδος")
             .agg(Μετοχές=("Σύμβολο", "count"), wc=("wc", "sum"), w=("w", "sum")).reset_index())
        g["Μεταβολή %"] = g["wc"] / g["w"]
        st.markdown("**Κλάδοι σήμερα** (σταθμισμένα με την κεφαλαιοποίηση)")
        st.dataframe(g.sort_values("Μεταβολή %", ascending=False)[["Κλάδος", "Μετοχές", "Μεταβολή %"]]
                     .style.map(color, subset=["Μεταβολή %"]), hide_index=True, width="stretch",
                     column_config=COLS)


with tab_mkt:
    market_tab()

with tab_all:
    df, at = stocks()
    names_gr = gr_names()
    if df.empty:
        st.warning("Δεν ήταν δυνατή η λήψη της λίστας μετοχών αυτή τη στιγμή.")
    else:
        d = df.copy()
        d["Τζίρος"] = d["Τιμή"] * d["Όγκος"].fillna(0)
        d["Ελληνική επωνυμία"] = [names_gr.get(s) or X.SEED.get(s, "") for s in d["Σύμβολο"]]
        f1, f2, f3 = st.columns([3, 2, 2])
        qtxt = f1.text_input("🔎 Αναζήτηση (ελληνικά, αγγλικά, greeklish ή σύμβολο)", key="ax_q",
                             placeholder="π.χ. Πειραιώς, ΔΕΗ, mytilineos, OTE")
        sectors = ["Όλοι"] + sorted(x for x in d["Κλάδος"].astype(str).unique() if x)
        uistate.ensure("ax_sector", sectors, "Όλοι")
        sector = f2.selectbox("Κλάδος", sectors, key="ax_sector")
        sorts = ["Κεφαλαιοποίηση", "Μεταβολή %", "Τζίρος", "Μερ. απόδοση", "Σύμβολο"]
        uistate.ensure("ax_sort", sorts, "Κεφαλαιοποίηση")
        sort = f3.selectbox("Ταξινόμηση", sorts, key="ax_sort")
        if qtxt.strip():
            hits = [s for s, _ in X.search(qtxt, df, names_gr, limit=50)]
            d = d[d["Σύμβολο"].isin(hits)]
        if sector != "Όλοι":
            d = d[d["Κλάδος"] == sector]
        d = d.sort_values(sort, ascending=(sort == "Σύμβολο"), na_position="last").reset_index(drop=True)
        st.caption(f"{len(d)} από {len(df)} μετοχές · πάτα σε μια γραμμή για πλήρη ανάλυση · τιμές με "
                   f"καθυστέρηση {X.DELAY_MIN}' · {at:%H:%M}")
        clickable(d, ["Σύμβολο", "Όνομα", "Ελληνική επωνυμία", "Τιμή", "Μεταβολή %", "Τζίρος", "Κεφαλαιοποίηση",
                      "Κλάδος", "P/E", "Μερ. απόδοση"], key="ax_all", height=600 if len(d) > 15 else "auto")
        st.download_button("⬇️ Λήψη λίστας (CSV)", d.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"athex_{datetime.now(X.TZ):%Y%m%d_%H%M}.csv", mime="text/csv")

with tab_ann:
    st.caption(f"Επίσημες ανακοινώσεις εισηγμένων από το {X.SOURCE} (ενημέρωση κάθε 10 λεπτά). "
               "Πάτα τον τίτλο για ολόκληρη την ανακοίνωση στον ιστότοπο του χρηματιστηρίου.")
    items = feed("announcements")
    fq = st.text_input("Φίλτρο εταιρείας", key="ax_ann_q", placeholder="π.χ. ΔΕΗ ή PPC")
    if fq.strip():
        k = X.norm(fq)
        items = [i for i in items if k in X.norm(i["company"] + i["title"] + i.get("symbol", ""))]
    item_list(items, "ann")

with tab_div:
    st.caption(f"Εταιρικές πράξεις από το {X.SOURCE}: αποκοπές μερισμάτων, επιστροφές κεφαλαίου, αυξήσεις, "
               "διασπάσεις, διαγραφές κ.ά.")
    items = feed("corporate")
    only = st.toggle("Μόνο μερίσματα / διανομές", value=False, key="ax_div_only")
    if only:
        items = [i for i in items if X.is_distribution(i)]
    item_list(items, "div")

with tab_cal:
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown("**Επόμενες αργίες (κλειστό χρηματιστήριο)**")
        hol = X.upcoming_holidays(400)
        st.dataframe(pd.DataFrame([{"Ημερομηνία": d.strftime("%d/%m/%Y"), "Ημέρα": ["Δευ", "Τρι", "Τετ", "Πεμ", "Παρ",
                                                                                  "Σαβ", "Κυρ"][d.weekday()],
                                    "Αργία": n} for d, n in hol]), hide_index=True, width="stretch")
        st.caption(f"Πηγή: επίσημο ημερολόγιο συναλλαγών {X.SOURCE} (έλεγχος {X.CHECKED}). "
                   f"Γνωστές αργίες έως {X.HOLIDAYS_KNOWN_UNTIL:%d/%m/%Y}.")
    with c2:
        st.markdown("**Ωράριο συνεδρίασης (Κύρια Αγορά)**")
        st.markdown("- 10:00–10:15 προσυνεδρίαση (δημοπρασία ανοίγματος)\n"
                    "- **10:15–17:10 συνεχής διαπραγμάτευση**\n"
                    "- 17:10–17:20 δημοπρασία κλεισίματος → τιμή κλεισίματος\n"
                    "- 17:20 έως 17:25 συναλλαγές στην τιμή κλεισίματος")
        st.markdown("**Εκκαθάριση:** T+1 (η μετοχή/τα χρήματα «κάθονται» την επόμενη εργάσιμη).")
        st.markdown("**Φόρος πώλησης μετοχών:** 0,1% στην αξία πώλησης.")
        st.page_link("views/calendars.py", label="Ημερολόγιο αποτελεσμάτων & μερισμάτων για τις μετοχές σου",
                     icon=":material/event:")

with tab_news:
    st.caption("Ειδήσεις από Capital.gr, Οικονομικό Ταχυδρόμο και Ναυτεμπορική για συγκεκριμένη εταιρεία.")
    df, _ = stocks()
    names_gr = gr_names()
    opts = sorted(set(X.SEED) | set(df["Σύμβολο"]) if len(df) else set(X.SEED))
    pick = st.selectbox("Εταιρεία", opts, key="ax_news_sym",
                        format_func=lambda s: f"{s.removesuffix('.AT')} – {names_gr.get(s) or X.SEED.get(s, '')}")
    en = df.loc[df["Σύμβολο"] == pick, "Όνομα"].tolist() if len(df) else []
    hits = X.news_for(greek_news(), [names_gr.get(pick, ""), X.SEED.get(pick, ""), *en])
    if not hits:
        st.info("Δεν βρέθηκαν πρόσφατες ειδήσεις για αυτή την εταιρεία στις ελληνικές πηγές.")
    for n in hits[:30]:
        st.markdown(f"- [{n['title']}]({n['url']}) · <span style='color:#777'>{n['source']}"
                    f"{' · ' + n['when'].strftime('%d/%m %H:%M') if n.get('when') is not None else ''}</span>",
                    unsafe_allow_html=True)

st.divider()
st.caption(legal.disclosure(datetime.now(X.TZ).strftime("%d/%m/%Y"),
                            source=f"Yahoo Finance (τιμές, καθυστέρηση {X.DELAY_MIN}'), {X.SOURCE} (ανακοινώσεις, αργίες)"))
uistate.persist("athex")
