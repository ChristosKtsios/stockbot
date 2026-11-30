#!/usr/bin/env python3
"""
Telegram bot
============
Δύο τρόποι λειτουργίας:

1) Διαδραστικό (τρέχει συνέχεια σε υπολογιστή/server):
       python telegram_bot.py
   Στέλνεις στο bot «OPAP.AT» ή «Mytilineos» και σου απαντά με την ανάλυση.
   Εντολές: /chart, /backtest, /watch, /unwatch, /list, /help
   Κάθε εργάσιμη στις 18:30 (ώρα Ελλάδας) ελέγχει τη λίστα παρακολούθησης
   και σε ειδοποιεί αν άλλαξε το σήμα.

2) Μόνο ειδοποιήσεις (για δωρεάν GitHub Actions, χωρίς server):
       python telegram_bot.py --check
   Ελέγχει τις μετοχές του watchlist.txt και στέλνει μήνυμα ΜΟΝΟ όταν
   εμφανίστηκε νέο σήμα ΑΓΟΡΑΣ ή ΠΩΛΗΣΗΣ.

Μεταβλητές περιβάλλοντος:
   TELEGRAM_TOKEN    – από τον @BotFather
   TELEGRAM_CHAT_ID  – το δικό σου chat id (μόνο εσύ θα μπορείς να το χρησιμοποιείς)
"""
import asyncio
import datetime as dt
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import analysis as A

TOKEN = os.getenv("TELEGRAM_TOKEN", "")
OWNER = os.getenv("TELEGRAM_CHAT_ID", "")
WATCH_FILE = Path(__file__).with_name("watchlist.txt")
ATHENS = ZoneInfo("Europe/Athens")


# ------------------------- λίστα παρακολούθησης -------------------------
def load_watchlist() -> list[str]:
    if not WATCH_FILE.exists():
        return []
    return [l.strip().upper() for l in WATCH_FILE.read_text().splitlines()
            if l.strip() and not l.startswith("#")]


def save_watchlist(items: list[str]) -> None:
    WATCH_FILE.write_text("\n".join(sorted(set(items))) + "\n")


# ------------------------- έλεγχος για νέα σήματα -------------------------
def new_signal(ticker: str) -> str | None:
    """Μήνυμα όταν αλλάζει σήμερα η προτεινόμενη θέση ή ο κίνδυνος πτώσης περνά σε «υψηλό»."""
    import forecast as F
    df, name = A.get_data(ticker, "5y")
    fc, fc_prev = F.forecast(df), F.forecast(df.iloc[:-1])
    msgs = []
    if fc["exposure"] != fc_prev["exposure"]:
        act = "🟢 ΑΥΞΗΣΗ θέσης" if fc["exposure"] > fc_prev["exposure"] else "🔴 ΜΕΙΩΣΗ θέσης"
        msgs.append(f"{act}: {fc_prev['exposure']:.0%} → {fc['exposure']:.0%}")
    if fc["drop_risk"] >= 0.20 > fc_prev["drop_risk"]:
        msgs.append(f"⚠️ Ο κίνδυνος πτώσης ανέβηκε στο {F.risk_text(fc['drop_risk'])}")
    if msgs:
        return f"🔔 {ticker} – {name}\n" + "\n".join(msgs) + "\n\n" + A.report(ticker, df, name, compact=True)
    return None


def check_all() -> list[str]:
    msgs = []
    for t in load_watchlist():
        try:
            m = new_signal(t)
            if m:
                msgs.append(m)
        except Exception as e:
            msgs.append(f"❌ {t}: {e}")
    return msgs


def check_mode() -> None:
    """Για GitHub Actions: μία εκτέλεση, αποστολή μέσω HTTP."""
    import requests
    if not TOKEN or not OWNER:
        sys.exit("Λείπουν TELEGRAM_TOKEN / TELEGRAM_CHAT_ID")
    msgs = check_all()
    print(f"{len(load_watchlist())} μετοχές ελέγχθηκαν, {len(msgs)} νέα σήματα.")
    for m in msgs:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      data={"chat_id": OWNER, "text": m[:4000]}, timeout=20)


# ------------------------- διαδραστικό bot -------------------------
def interactive_mode() -> None:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
    from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                              ContextTypes, MessageHandler, filters)

    def allowed(update: Update) -> bool:
        return not OWNER or str(update.effective_chat.id) == str(OWNER)

    async def guard(update: Update) -> bool:
        if allowed(update):
            return True
        await update.effective_message.reply_text("⛔ Δεν έχεις πρόσβαση σε αυτό το bot.")
        return False

    async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        cid = update.effective_chat.id
        txt = ("📈 *Bot Τεχνικής Ανάλυσης*\n\n"
               "Στείλε μου σύμβολο (π.χ. `OPAP.AT`, `AAPL`) ή όνομα εταιρείας.\n\n"
               "/chart ΣΥΜΒΟΛΟ – γράφημα με σήματα\n"
               "/backtest ΣΥΜΒΟΛΟ – πώς θα είχε πάει η στρατηγική\n"
               "/watch ΣΥΜΒΟΛΟ – ειδοποίηση όταν αλλάζει σήμα\n"
               "/unwatch ΣΥΜΒΟΛΟ – διαγραφή από τη λίστα\n"
               "/list – η λίστα σου\n\n"
               "_Εκπαιδευτικό εργαλείο – όχι επενδυτική συμβουλή._")
        if not OWNER:
            txt += f"\n\n⚙️ Το chat id σου είναι `{cid}`. Βάλ' το στο TELEGRAM\\_CHAT\\_ID για να κλειδώσεις το bot."
        await update.message.reply_text(txt, parse_mode="Markdown")

    async def run_analysis(msg, ticker: str, backtest: bool = False):
        wait = await msg.reply_text(f"⏳ Ανάλυση {ticker}…")
        try:
            df, name = await asyncio.to_thread(A.get_data, ticker, "3y" if backtest else A.PERIOD)
            text = await asyncio.to_thread(A.report, ticker, df, name, backtest, True)
            await wait.edit_text(text[:4000])
        except Exception as e:
            await wait.edit_text(f"❌ {e}")

    async def resolve_and_run(update: Update, query: str, action: str = "a"):
        q = query.strip()
        if q.isupper() or "." in q:
            return await dispatch(update.effective_message, q.upper(), action)
        results = await asyncio.to_thread(A.search_ticker, q)
        if not results:
            return await dispatch(update.effective_message, q.upper(), action)
        kb = [[InlineKeyboardButton(f"{s} – {n[:30]} [{e}]", callback_data=f"{action}|{s}")]
              for s, n, e in results[:6]]
        await update.effective_message.reply_text("Ποια εννοείς;", reply_markup=InlineKeyboardMarkup(kb))

    async def dispatch(msg, ticker: str, action: str):
        if action == "c":
            wait = await msg.reply_text(f"⏳ Γράφημα {ticker}…")
            try:
                from charts import chart_png
                df, name = await asyncio.to_thread(A.get_data, ticker)
                png = await asyncio.to_thread(chart_png, ticker, df)
                _, total, dec = A.analyze(df)
                await msg.reply_photo(png, caption=f"{ticker} – {name}\n{dec} (σκορ {total:+d})")
                await wait.delete()
            except Exception as e:
                await wait.edit_text(f"❌ {e}")
        else:
            await run_analysis(msg, ticker, backtest=(action == "b"))

    async def on_text(update: Update, ctx):
        if await guard(update):
            await resolve_and_run(update, update.message.text)

    async def on_button(update: Update, ctx):
        if not await guard(update):
            return
        q = update.callback_query
        await q.answer()
        action, ticker = q.data.split("|", 1)
        await q.edit_message_text(f"Επιλογή: {ticker}")
        await dispatch(q.message, ticker, action)

    def cmd_with_arg(action: str):
        async def handler(update: Update, ctx):
            if not await guard(update):
                return
            if not ctx.args:
                return await update.message.reply_text("Γράψε και σύμβολο, π.χ. /chart OPAP.AT")
            await resolve_and_run(update, " ".join(ctx.args), action)
        return handler

    async def watch(update: Update, ctx):
        if not await guard(update) or not ctx.args:
            return
        items = load_watchlist() + [a.upper() for a in ctx.args]
        save_watchlist(items)
        await update.message.reply_text("👀 Παρακολουθώ: " + ", ".join(load_watchlist()))

    async def unwatch(update: Update, ctx):
        if not await guard(update) or not ctx.args:
            return
        drop = {a.upper() for a in ctx.args}
        save_watchlist([t for t in load_watchlist() if t not in drop])
        await update.message.reply_text("Λίστα: " + (", ".join(load_watchlist()) or "(κενή)"))

    async def show_list(update: Update, ctx):
        if await guard(update):
            await update.message.reply_text("Λίστα: " + (", ".join(load_watchlist()) or "(κενή)"))

    async def daily_job(ctx: ContextTypes.DEFAULT_TYPE):
        if not OWNER:
            return
        for m in await asyncio.to_thread(check_all):
            await ctx.bot.send_message(OWNER, m[:4000])

    if not TOKEN:
        sys.exit("Λείπει το TELEGRAM_TOKEN")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("chart", cmd_with_arg("c")))
    app.add_handler(CommandHandler("backtest", cmd_with_arg("b")))
    app.add_handler(CommandHandler("watch", watch))
    app.add_handler(CommandHandler("unwatch", unwatch))
    app.add_handler(CommandHandler("list", show_list))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    # μετά το κλείσιμο του Χρηματιστηρίου Αθηνών (17:20)
    app.job_queue.run_daily(daily_job, time=dt.time(18, 30, tzinfo=ATHENS), days=(1, 2, 3, 4, 5))
    print("🤖 Το bot τρέχει. Ctrl+C για τερματισμό.")
    app.run_polling()


if __name__ == "__main__":
    check_mode() if "--check" in sys.argv else interactive_mode()
