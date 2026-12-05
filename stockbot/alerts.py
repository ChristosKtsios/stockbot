#!/usr/bin/env python3
"""
Ειδοποιήσεις στο κινητό για τους χρήστες της ιστοσελίδας
========================================================
Για κάθε χρήστη με ενεργές ειδοποιήσεις (ntfy ή Telegram, σελίδα «Λογαριασμός»):
  • 🟢 ΑΓΟΡΑ / 🔴 ΠΩΛΗΣΗ: όταν αλλάζει η προτεινόμενη θέση σε μετοχή που έχει ή παρακολουθεί,
    με πόσες μετοχές περίπου και το εκτιμώμενο κόστος συναλλαγής στη χρηματιστηριακή του,
  • ⚠️ όταν ο κίνδυνος πτώσης περνά πάνω από 20%,
  • 💡 τις πρώτες εργάσιμες κάθε μήνα: τις κορυφαίες προτάσεις στο χρηματιστήριο που επέλεξε.
Κάθε ειδοποίηση στέλνεται μία φορά. Τρέχει μετά το κλείσιμο Ευρώπης και ΗΠΑ.

Χρειάζεται: DATABASE_URL (ίδια βάση με την ιστοσελίδα). Για Telegram: TELEGRAM_TOKEN.
"""
import sys
from datetime import date

import pandas as pd

import db
import legal
import fees as Fe
import fx
import forecast as F
import ranking as K
from exchanges import EXCHANGES
from notify import send_all
from prefs import broker_for_user


def channels(uid: int) -> dict:
    return {"ntfy_topic": db.get_setting(uid, "ntfy_topic", "") or "",
            "telegram_chat_id": db.get_setting(uid, "telegram_chat_id", "") or ""}


def main() -> int:
    try:
        n = db.purge_alert_log(730)                 # GDPR: ελαχιστοποίηση – ημερολόγιο ειδοποιήσεων 24 μήνες
        if n:
            print(f"Σβήστηκαν {n} παλιές εγγραφές ειδοποιήσεων.")
    except Exception as e:
        print("purge:", e)
    uids = sorted({u for u, _ in db.users_with_setting("ntfy_topic")} | {u for u, _ in db.users_with_setting("telegram_chat_id")})
    if not uids:
        print("Κανένας χρήστης με ενεργές ειδοποιήσεις.")
        return 0
    jobs = {}
    for uid in uids:
        held = {}
        for h in db.list_holdings(uid):
            held[h["ticker"]] = held.get(h["ticker"], 0) + h["quantity"]
        jobs[uid] = dict(tv=float(db.get_setting(uid, "target_vol", F.DEFAULT_TARGET_VOL)), held=held,
                         tickers=set(held) | set(db.get_watchlist(uid)), broker=broker_for_user(uid))
    data = K.fetch_many(sorted(set().union(*[j["tickers"] for j in jobs.values()])), "5y")
    sent = 0
    for uid, j in jobs.items():
        lines, urgent = [], False
        for t in sorted(j["tickers"]):
            d = data.get(t)
            if d is None or len(d) < 300:
                continue
            fc, prev = F.forecast(d, j["tv"]), F.forecast(d.iloc[:-1], j["tv"])
            msg = []
            if fc["exposure"] != prev["exposure"]:
                up = fc["exposure"] > prev["exposure"]
                if legal.public_mode():
                    head = "📈 Το μοντέλο αυξάνει την έκθεση" if up else "📉 Το μοντέλο μειώνει την έκθεση"
                else:
                    head = "🟢 ΑΓΟΡΑ (αύξηση θέσης)" if up else "🔴 ΠΩΛΗΣΗ (μείωση θέσης)"
                part = f"{head} {prev['exposure']:.0%} → {fc['exposure']:.0%}"
                qty = 0 if legal.public_mode() else j["held"].get(t, 0)
                if qty and prev["exposure"] > 0:
                    n = qty * abs(fc["exposure"] / prev["exposure"] - 1)
                    amount = fx.to_eur(n * fc["price"], fx.currency_of(t), fx.rates_to_eur([fx.currency_of(t)]))
                    import crypto as CR
                    units = f"{n:.6f} {CR.coin(t)}" if CR.is_crypto(t) else f"{n:,.0f} μετοχές"
                    part += f"\n   ≈ {units} (≈{amount:,.0f}€)"
                    if j["broker"]:
                        c = Fe.trade_cost(j["broker"], Fe.market_of(t), amount, "buy" if up else "sell", fc["price"])
                        if c:
                            part += f" · κόστος ≈ {c['total']:,.2f}€ στη {j['broker'].name}"
                msg.append(part)
                urgent = urgent or not up
            if fc["drop_risk"] >= 0.20 > prev["drop_risk"]:
                msg.append(f"⚠️ κίνδυνος πτώσης {F.risk_text(fc['drop_risk'])}")
                urgent = True
            if msg and db.mark_alert(uid, t, fc["date"]):
                tag = "💼" if t in j["held"] else "👀"
                lines.append(f"{tag} {t} ({fc['price']:,.2f})\n   " + "\n   ".join(msg))
        if lines:
            ok = send_all(channels(uid), "🔔 Σήματα μετοχών", "\n\n".join(lines) + "\n\n" + legal.ALERT_FOOTER,
                          priority="high" if urgent else "default")
            sent += bool(ok)

        # 💡 μηνιαίες προτάσεις (μία φορά τον μήνα, τις πρώτες εργάσιμες)
        ex_suffix = db.get_setting(uid, "ideas_exchange", None)
        today = date.today()
        if ex_suffix is not None and today.day <= 7 and db.mark_alert(uid, "__IDEAS__", today.strftime("%Y-%m")):
            ex = next((e for e in EXCHANGES if e.suffix == ex_suffix), None)
            if ex:
                syms = [s["symbol"] for s in K.top_stocks(ex, 50)] or K.fallback_list(ex)
                R = K.rank(K.fetch_many(syms, "2y"), j["tv"])
                picks = R[R.category == "⭐ Πρόταση"].head(5) if not R.empty else R
                if len(picks):
                    txt = "\n".join(f"• {r.ticker}: ορμή {r.mom_12_1:+.0%}, κίνδυνος {F.risk_text(r.drop_risk)}" for r in picks.itertuples())
                    send_all(channels(uid), f"💡 Προτάσεις μήνα – {ex.name}",
                             txt + "\n\nΙδέες για περαιτέρω έρευνα, όχι επενδυτική συμβουλή.")
        # 🧺 προτεινόμενο / εικονικό χαρτοφυλάκιο
        paper = None if legal.public_mode() else db.get_setting(uid, "paper_portfolio", None)
        if paper:
            import json
            import portfolio_engine as PE
            pp = json.loads(paper)
            pdata = K.fetch_many(pp["tickers"], "5y")
            if len(pdata) >= 6:
                cp = PE.current_portfolio(pdata, pp["capital"], pp["tv"], **pp.get("cfg", {}))
                ex_now, ex_prev = float(cp["sim"]["exposure"].iloc[-1]), float(cp["sim"]["exposure"].iloc[-2])
                last_day = str(cp["sim"]["exposure"].index[-1].date())
                if ex_now != ex_prev and db.mark_alert(uid, "__MODELX__", last_day):
                    act = "🟢 ΑΓΟΡΑ: αύξηση" if ex_now > ex_prev else "🔴 ΠΩΛΗΣΗ: μείωση"
                    send_all(channels(uid), "🧺 Χαρτοφυλάκιο", f"{act} συνολικής έκθεσης σε μετοχές {ex_prev:.0%} → {ex_now:.0%}.",
                             priority="high" if ex_now < ex_prev else "default")
                month_end = cp["sim"]["weights"].index[-1]
                if (month_end + pd.offsets.BDay(1)).month != month_end.month and db.mark_alert(uid, "__MODEL__", month_end.strftime("%Y-%m")):
                    txt = "\n".join(f"• {r['ticker']}: {r['amount']:,.2f}€" for r in cp["picks"])
                    send_all(channels(uid), "🧺 Μηνιαία αναδιάρθρωση",
                             f"Σε μετοχές {cp['exposure']:.0%}, μετρητά {cp['cash']:,.2f}€\n{txt}\n\nΑποτέλεσμα υπολογισμών, όχι επενδυτική συμβουλή.")
    print(f"{len(jobs)} χρήστες, {sent} ειδοποιήσεις σημάτων.")
    return 0


def check_prices() -> int:
    """Ειδοποιήσεις τιμής και τεχνικών όρων: τρέχει κάθε 15' τις ώρες αγοράς.
    «Πάνω/κάτω από», RSI: μία φορά και απενεργοποιούνται. «Κίνηση ημέρας» και οι διασταυρώσεις / νέα υψηλά:
    το πολύ μία φορά τη μέρα και μένουν ενεργές."""
    import market as M
    al = db.list_price_alerts(active_only=True)
    if not al:
        print("Καμία ενεργή ειδοποίηση τιμής.")
        return 0
    tech = sorted({a["ticker"] for a in al if a["kind"] in db.TECH_KINDS})
    plain = sorted({a["ticker"] for a in al if a["kind"] not in db.TECH_KINDS} - set(tech))
    data = {}
    if plain:
        data.update(M.download(plain, period="5d", interval="1d"))
    if tech:
        data.update(M.download(tech, period="2y", interval="1d"))          # αρκετή ιστορία για SMA 200 / 52 εβδ.
    sent = 0
    for a in al:
        d = data.get(a["ticker"])
        ch = channels(a["user_id"])
        if d is None or len(d) < 2 or not (ch["ntfy_topic"] or ch["telegram_chat_id"]):
            continue
        price, prev = float(d.Close.iloc[-1]), float(d.Close.iloc[-2])
        k = a["kind"]
        hit = db.check_tech_alert(k, a["value"], d.Close) if k in db.TECH_KINDS else \
            db.check_alert(k, a["value"], price, prev)
        if not hit:
            continue
        daily = k in ("move", "sma200_up", "sma200_down", "golden", "death", "high52", "low52")
        if daily and not db.mark_alert(a["user_id"], f"__PX{a['id']}__", str(d.index[-1].date())):
            continue
        if k in ("rsi_below", "rsi_above"):
            import technicals as TA
            what = (f"– RSI (14) {'κάτω' if k == 'rsi_below' else 'πάνω'} από {a['value']:g} "
                    f"(τώρα {float(TA._rsi(d.Close.dropna()).iloc[-1]):.0f})")
        elif k in db.TECH_KINDS:
            what = "– " + db.ALERT_KINDS[k]
        else:
            what = {"above": f"πέρασε πάνω από {a['value']:,.2f}", "below": f"έπεσε κάτω από {a['value']:,.2f}",
                    "move": f"κινείται {price / prev - 1:+.1%} σήμερα (όριο ±{a['value']:g}%)"}[k]
        txt = f"{a['ticker']} {what}\nΤιμή τώρα: {price:,.2f}" + (f"\n📝 {a['note']}" if a.get("note") else "")
        if send_all(ch, f"🔔 Ειδοποίηση – {a['ticker']}", txt + "\n\nΟρίστηκε από εσένα · δεν είναι σύσταση.",
                    priority="high"):
            db.trigger_price_alert(a["id"], price, keep_active=daily)
            sent += 1
    print(f"{len(al)} ενεργές ειδοποιήσεις τιμής, {sent} στάλθηκαν.")
    return 0


if __name__ == "__main__":
    sys.exit(check_prices() if "--prices" in sys.argv else main())
