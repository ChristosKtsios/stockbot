from datetime import timezone
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.io as pio
import streamlit as st

import analysis as A
import db
import design
import uistate
from plotting import figure_html

user = st.session_state.user
try:
    TZ = ZoneInfo(st.context.timezone or "Europe/Athens")
except Exception:
    TZ = ZoneInfo("Europe/Athens")


@st.cache_data(ttl=900, show_spinner=False)
def current(ticker):
    df, _ = A.get_data(ticker, "1y")
    return float(df["Close"].iloc[-1]), f"{df.index[-1]:%Y-%m-%d}"


def local(dt):
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ).strftime("%d/%m/%Y %H:%M")


st.title("Αποθηκευμένες αναλύσεις")
st.caption("Οι αναλύσεις και τα διαγράμματα που έχεις αποθηκεύσει. Τα βλέπεις μόνο εσύ.")

tab_saved, tab_draw = st.tabs(["Αποθηκευμένες αναλύσεις", "✏️ Τα σχέδιά μου"])


# ============================ αποθηκευμένες ============================
ALL, NONE, TRASH = "all", "none", "trash"


def safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in " -_.()" else "_" for ch in name).strip() or "_"


def render_item(i, fmap, in_trash=False):
    aid = i["id"]
    where = fmap.get(i.get("folder_id"), {}).get("path")
    title = (f"**{i['ticker']}** · {i['name']} · {local(i['created_at'])} · τιμή {design.num(i['price'])}"
             + (f" · 📁 {where}" if where else ""))
    with st.expander(title):
        if in_trash:
            st.caption(f"Στον κάδο από {local(i['deleted_at'])}. Μένει εδώ μέχρι να το επαναφέρεις ή να το "
                       "διαγράψεις οριστικά εσύ – δεν σβήνεται ποτέ μόνο του.")
            r1, r2 = st.columns(2)
            if r1.button("↩️ Επαναφορά", key=f"rs{aid}", type="primary", width="stretch"):
                db.restore_analysis(user["id"], aid)
                st.rerun()
            with r2.popover("Οριστική διαγραφή", icon=":material/delete_forever:", width="stretch"):
                st.write("Σβήνεται για πάντα και **δεν** αναιρείται.")
                if st.button("Ναι, οριστική διαγραφή", key=f"pd{aid}", type="primary"):
                    db.delete_analysis(user["id"], aid)
                    st.rerun()
        st.metric("Τιμή τη στιγμή της αποθήκευσης", design.num(i['price']))
        _dd = "/".join(reversed(str(i["data_date"])[:10].split("-")))
        st.caption(f"{i['exchange']}. Τιμές έως {_dd}.")
        if in_trash:
            return

        # ---- σύγκριση με σήμερα ----
        if st.toggle("Σύγκριση με σήμερα", key=f"cmp{aid}"):
            try:
                with st.spinner("Φόρτωση τρέχουσας τιμής…"):
                    px, dd = current(i["ticker"])
                st.metric(f"Τιμή σήμερα ({dd})", design.num(px), f"{design.pct(px / i['price'] - 1)} από την αποθήκευση")
            except Exception as e:
                st.error(str(e))

        # ---- διάγραμμα ----
        if st.toggle("Εμφάνιση διαγράμματος", key=f"fig{aid}"):
            fj = db.get_figure(user["id"], aid)
            if fj:
                st.plotly_chart(pio.from_json(fj), width="stretch", key=f"pl{aid}")
                st.download_button("Λήψη διαγράμματος (HTML)", figure_html(fj),
                                   file_name=f"{i['ticker']}_{i['data_date']}.html",
                                   mime="text/html", icon=":material/download:", key=f"dl{aid}")

        # ---- φάκελος ----
        fopts = [None] + list(fmap)
        mv1, mv2 = st.columns([3, 1])
        dest = mv1.selectbox("Φάκελος", fopts, index=fopts.index(i.get("folder_id")) if i.get("folder_id") in fopts else 0,
                             format_func=lambda f: "📥 Χωρίς φάκελο" if f is None else f"📁 {fmap[f]['path']}",
                             key=f"mvsel{aid}")
        if mv2.button("Μετακίνηση", key=f"mv{aid}", width="stretch", disabled=dest == i.get("folder_id")):
            db.move_analysis(user["id"], aid, dest)
            st.toast("Μετακινήθηκε")
            st.rerun()

        # ---- σημείωση / κάδος ----
        note = st.text_area("Σημείωση", value=i["note"] or "", key=f"note{aid}")
        b1, b2, b3 = st.columns(3)
        if b1.button("Αποθήκευση σημείωσης", key=f"sn{aid}", width="stretch"):
            db.update_note(user["id"], aid, note)
            st.toast("Η σημείωση αποθηκεύτηκε")
        if b2.button("Άνοιγμα διαγράμματος τώρα", key=f"re{aid}", width="stretch"):
            st.session_state.open_ticker = i["ticker"]
            st.switch_page("views/analyze.py")
        if b3.button("Στον κάδο", key=f"del{aid}", icon=":material/delete:", width="stretch",
                     help="Δεν χάνεται: την επαναφέρεις από τον «🗑️ Κάδο»."):
            db.trash_analysis(user["id"], aid)
            st.toast("Μεταφέρθηκε στον κάδο – επαναφέρεται όποτε θέλεις", icon="🗑️")
            st.rerun()


def build_zip(uid, items, fmap=None) -> bytes:
    """Όλες οι αναλύσεις ως αρχεία HTML σε φακέλους όπως στη σελίδα + τα σχέδια σε JSON."""
    import io
    import json
    import zipfile
    fmap = fmap or {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i in items:
            fj = db.get_figure(uid, i["id"])
            if not fj:
                continue
            folder = fmap.get(i.get("folder_id"), {}).get("path")
            sub = "/".join(safe(x) for x in folder.split(" / ")) + "/" if folder else ""
            base = safe(f"{i['ticker']}_{i['data_date']}_{i['id']}".replace("^", ""))
            z.writestr(f"analyses/{sub}{base}.html", figure_html(fj))
        drawings = {d["ticker"]: db.get_drawings(uid, d["ticker"]) for d in db.drawings_index(uid)}
        z.writestr("drawings.json", json.dumps(drawings, ensure_ascii=False, indent=1, default=str))
        z.writestr("README.txt", "Αρχεία από το StockBot. Οι φάκελοι είναι όπως στη σελίδα. Τα .html ανοίγουν με "
                                 "διπλό κλικ (χρειάζεται internet για τη βιβλιοθήκη Plotly). Το drawings.json έχει "
                                 "τα σχέδιά σου ανά σύμβολο.")
    return buf.getvalue()


with tab_saved:
    uid = user["id"]
    folders = db.list_folders(uid)
    fmap = {f["id"]: f for f in folders}
    items_all = db.list_analyses(uid)
    trash = db.list_analyses(uid, trash=True)

    # ---- επιλογή φακέλου ----
    count = {}
    for i in items_all:
        count[i.get("folder_id")] = count.get(i.get("folder_id"), 0) + 1
    views = [ALL, NONE] + [f"f{f['id']}" for f in folders] + [TRASH]

    def vlabel(v):
        if v == ALL:
            return f"📂 Όλες ({len(items_all)})"
        if v == NONE:
            return f"📥 Χωρίς φάκελο ({count.get(None, 0)})"
        if v == TRASH:
            return f"🗑️ Κάδος ({len(trash)})"
        f = fmap[int(v[1:])]
        n = sum(count.get(x, 0) for x in {f["id"]} | db._descendants(folders, f["id"]))
        return f"{'　' * f['depth']}📁 {f['name']} ({n})"

    uistate.bind("portfolio", {"pf_view": (ALL, None), "pf_sub": (True, None)})
    uistate.ensure("pf_view", views, ALL)
    c1, c2, c3 = st.columns([3, 2, 1.4])
    view = c1.selectbox("Φάκελος", views, format_func=vlabel, key="pf_view")
    chosen = c2.multiselect("Φίλτρο μετοχής", sorted({i["ticker"] for i in items_all}), placeholder="Όλες")
    if c3.button("Λήψη όλων (.zip)", icon=":material/download:", width="stretch",
                 help="Όλα τα διαγράμματα σε ένα αρχείο .zip, με τους φακέλους σου"):
        with st.spinner("Δημιουργία αρχείου…"):
            st.session_state["_all_zip"] = build_zip(uid, items_all, fmap)
    if st.session_state.get("_all_zip"):
        c3.download_button("Αποθήκευση αρχείου", st.session_state["_all_zip"], file_name="stockbot_analyses.zip",
                           icon=":material/save:",
                           mime="application/zip", width="stretch", key="dl_all")

    # ---- διαχείριση φακέλων ----
    with st.expander("Διαχείριση φακέλων", icon=":material/create_new_folder:"):
        pfx = lambda f: "— κορυφή —" if f is None else fmap[f]["path"]
        with st.form("new_folder", clear_on_submit=True, border=False):
            n1, n2, n3 = st.columns([3, 3, 1.3])
            nm = n1.text_input("Νέος φάκελος", max_chars=80, placeholder="π.χ. Τεχνολογία")
            par = n2.selectbox("Μέσα στον", [None] + list(fmap), format_func=pfx, key="nf_parent")
            n3.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            if n3.form_submit_button("➕ Δημιουργία", type="primary", width="stretch"):
                try:
                    db.create_folder(uid, nm, par)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        if folders:
            st.divider()
            e1, e2 = st.columns([3, 3])
            fsel = e1.selectbox("Φάκελος για αλλαγή", list(fmap), format_func=pfx, key="ed_folder")
            cur = fmap[fsel]
            with st.form(f"edit_folder_{fsel}", border=False):
                g1, g2, g3 = st.columns([3, 3, 1.3])
                newname = g1.text_input("Όνομα", value=cur["name"], max_chars=80)
                parents = [None] + [f for f in fmap if f != fsel]
                newpar = g2.selectbox("Μέσα στον", parents, index=parents.index(cur["parent_id"])
                                      if cur["parent_id"] in parents else 0, format_func=pfx)
                g3.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
                if g3.form_submit_button("Αποθήκευση", width="stretch"):
                    try:
                        db.rename_folder(uid, fsel, newname, newpar)
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            with e2.popover("Διαγραφή φακέλου", icon=":material/folder_delete:"):
                st.write(f"Σβήνεται μόνο ο φάκελος **{cur['path']}**. Οι αναλύσεις και οι υποφάκελοί του "
                         "**δεν** χάνονται: ανεβαίνουν ένα επίπεδο πάνω.")
                if st.button("Ναι, διαγραφή φακέλου", key=f"delf{fsel}", type="primary"):
                    db.delete_folder(uid, fsel)
                    st.rerun()

    # ---- λίστα ----
    if view == TRASH:
        shown = trash
        st.caption("Ό,τι στέλνεις στον κάδο μένει εδώ για πάντα, μέχρι να το επαναφέρεις ή να το σβήσεις "
                   "οριστικά εσύ.")
        if trash:
            with st.popover("Άδειασμα κάδου", icon=":material/delete_sweep:"):
                st.write(f"Σβήνονται **οριστικά** {len(trash)} αναλύσεις. Δεν αναιρείται.")
                if st.checkbox("Το καταλαβαίνω", key="empty_ok") and st.button("Άδειασμα", type="primary"):
                    for i in trash:
                        db.delete_analysis(uid, i["id"])
                    st.rerun()
    elif view == ALL:
        shown = items_all
    elif view == NONE:
        shown = [i for i in items_all if i.get("folder_id") is None]
    else:
        fid = int(view[1:])
        sub = st.toggle("Μαζί με τους υποφακέλους", key="pf_sub")
        ids = {fid} | (db._descendants(folders, fid) if sub else set())
        shown = [i for i in items_all if i.get("folder_id") in ids]
    if chosen:
        shown = [i for i in shown if i["ticker"] in chosen]

    if not items_all and not trash:
        st.info("Δεν έχεις αποθηκεύσει ακόμα καμία ανάλυση. Φτιάξε φακέλους παραπάνω και αποθήκευσε από την «Αναζήτηση & διάγραμμα».")
        st.page_link("views/analyze.py", label="Ψάξε μια μετοχή", icon=":material/search:")
    elif not shown:
        st.info("Δεν υπάρχει τίποτα εδώ.")
    else:
        if view != TRASH and len(shown) > 6:          # συνοπτικός πίνακας μόνο όταν είναι πολλές
            summary = pd.DataFrame([{"Μετοχή": i["ticker"], "Εταιρεία": i["name"],
                                     "Φάκελος": fmap.get(i.get("folder_id"), {}).get("path", "—"),
                                     "Αποθήκευση": local(i["created_at"]), "Τιμή τότε": i["price"],
                                     "Σημείωση": (i["note"] or "")[:60]} for i in shown])
            st.dataframe(summary, hide_index=True, width="stretch",
                         column_config={"Τιμή τότε": st.column_config.NumberColumn(format="%.2f")})
        for i in shown:
            render_item(i, fmap, in_trash=(view == TRASH))
    uistate.persist("portfolio")

# ============================ σχέδια ============================
def versions_box(ticker: str, key: str):
    vers = db.drawing_versions(user["id"], ticker)
    if not vers:
        st.caption("Δεν υπάρχουν ακόμα παλιότερες εκδόσεις.")
        return
    vlab = {v["id"]: f"{local(v['saved_at'])} · {v['shapes']} σχήματα, {v['notes']} σημειώσεις" for v in vers}
    pick = st.selectbox("Έκδοση", list(vlab), format_func=vlab.get, key=f"vs_{key}")
    if st.button("↩️ Επαναφορά αυτής της έκδοσης", key=f"vr_{key}", type="primary"):
        db.restore_drawing_version(user["id"], pick)
        st.toast("Επανήλθε – και η προηγούμενη κατάσταση κρατήθηκε στο ιστορικό")
        st.rerun()


with tab_draw:
    st.caption("Ό,τι σχεδιάζεις στις καρτέλες «Τεχν. Ανάλυση» και «Metastock» σώζεται αυτόματα ανά μετοχή, χωρίς όριο. "
               "Κρατάμε και **ιστορικό εκδόσεων** (μία ανά 10 λεπτά σχεδίασης και πάντα πριν από κάθε σβήσιμο), "
               "ώστε να γυρίσεις πίσω αν σβήσεις κάτι κατά λάθος.")
    dix = {d["ticker"]: d for d in db.drawings_index(user["id"]) if d["shapes"] or d["notes"]}
    allt = sorted(set(dix) | set(db.history_tickers(user["id"])))
    if not allt:
        st.info("Δεν έχεις σχέδια ακόμα. Άνοιξε μια μετοχή και σχεδίασε με τα εργαλεία στα αριστερά του "
                "διαγράμματος, στην «Τεχν. Ανάλυση» ή στο «Metastock».")
    for t in allt:
        d = dix.get(t)
        c1, c2, c3, c4 = st.columns([2, 3, 1.3, 1])
        base, ta = t.removesuffix("#TA"), t.endswith("#TA")
        c1.markdown(f"**{base}** · {'Τεχν. Ανάλυση' if ta else 'Metastock'}")
        c2.caption(f"{d['shapes']} σχέδια · {d['notes']} σημειώσεις · τελευταία αλλαγή {local(d['updated_at'])}"
                   if d else "κενό τώρα – υπάρχουν παλιές εκδόσεις")
        with c3.popover("🕘 Εκδόσεις", width="stretch"):
            versions_box(t, f"pf_{t}")
        if c4.button("Άνοιγμα", key=f"do{t}", width="stretch"):
            st.session_state.open_ticker = base
            st.switch_page("views/analyze.py")
