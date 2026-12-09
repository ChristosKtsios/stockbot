"""
Αποστολή email (επιβεβαίωση λογαριασμού, επαναφορά κωδικού, ειδοποίηση αλλαγής κωδικού).

Ρυθμίσεις στα Secrets (Streamlit) ή μεταβλητές περιβάλλοντος:
    SMTP_HOST     π.χ. smtp.gmail.com  ή  smtp-relay.brevo.com
    SMTP_PORT     587 (STARTTLS) ή 465 (SSL)
    SMTP_USER     ο λογαριασμός SMTP
    SMTP_PASSWORD κωδικός εφαρμογής (Gmail: "App password", όχι ο κανονικός κωδικός)
    SMTP_FROM     π.χ. "StockBot <noreply@to-domain-sou.gr>" (προαιρετικό· αλλιώς SMTP_USER)
    APP_URL       η διεύθυνση της σελίδας, π.χ. https://stockbot.streamlit.app

Για δοκιμές: MAIL_BACKEND=memory → τα μηνύματα μπαίνουν στη λίστα OUTBOX αντί να σταλούν.
"""
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

OUTBOX: list[EmailMessage] = []


def cfg(key: str, default: str = "") -> str:
    v = os.environ.get(key)
    if v:
        return v
    try:
        import streamlit as st
        return str(st.secrets.get(key, default))
    except Exception:
        return default


def _memory() -> bool:
    return cfg("MAIL_BACKEND") == "memory"


def configured() -> bool:
    return _memory() or bool(cfg("SMTP_HOST") and cfg("SMTP_USER") and cfg("SMTP_PASSWORD"))


def app_url() -> str:
    return (cfg("APP_URL") or "http://localhost:8501").rstrip("/")


def link(param: str, token: str) -> str:
    return f"{app_url()}/?{param}={token}"


def send(to: str, subject: str, text: str) -> bool:
    """Στέλνει απλό κείμενο. Επιστρέφει True αν στάλθηκε. Δεν πετάει εξαίρεση (για να μη σπάει η σελίδα)."""
    if not configured():
        return False
    msg = EmailMessage()
    sender = cfg("SMTP_FROM") or cfg("SMTP_USER") or "noreply@localhost"
    msg["From"] = sender if "<" in sender else formataddr(("StockBot", sender))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=(sender.split("@")[-1].strip(">") or "localhost"))
    msg.set_content(text + "\n\n— StockBot · μόνο ανάλυση, όχι επενδυτική συμβουλή.\n"
                           "Λαμβάνεις αυτό το μήνυμα επειδή έγινε ενέργεια στον λογαριασμό σου.")
    if _memory():
        OUTBOX.append(msg)
        return True
    host, port = cfg("SMTP_HOST"), int(cfg("SMTP_PORT", "587") or 587)
    try:
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=ctx, timeout=20) as s:
                s.login(cfg("SMTP_USER"), cfg("SMTP_PASSWORD"))
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as s:
                s.starttls(context=ctx)
                s.login(cfg("SMTP_USER"), cfg("SMTP_PASSWORD"))
                s.send_message(msg)
        return True
    except Exception as e:                       # π.χ. λάθος κωδικός SMTP· γράφεται στο log του server
        print(f"[mailer] αποτυχία αποστολής: {type(e).__name__}: {e}")
        return False


# ------------------------------ έτοιμα μηνύματα ------------------------------
def send_verify(to: str, token: str) -> bool:
    return send(to, "Επιβεβαίωσε το email σου",
                "Γεια σου!\n\nΓια να επιβεβαιώσεις το email του λογαριασμού σου, άνοιξε τον σύνδεσμο:\n\n"
                f"{link('verify', token)}\n\nΟ σύνδεσμος ισχύει 48 ώρες. Αν δεν έφτιαξες εσύ λογαριασμό, "
                "αγνόησε αυτό το μήνυμα.")


def send_reset(to: str, token: str) -> bool:
    return send(to, "Επαναφορά κωδικού",
                "Ζητήθηκε επαναφορά του κωδικού σου. Άνοιξε τον σύνδεσμο για να ορίσεις νέο κωδικό:\n\n"
                f"{link('reset', token)}\n\nΟ σύνδεσμος ισχύει 30 λεπτά και μόνο για μία χρήση. "
                "Αν δεν το ζήτησες εσύ, αγνόησέ το – ο κωδικός σου δεν αλλάζει.")


def send_changed(to: str) -> bool:
    return send(to, "Ο κωδικός σου άλλαξε",
                "Ο κωδικός του λογαριασμού σου μόλις άλλαξε.\n\nΑν το έκανες εσύ, δεν χρειάζεται τίποτα. "
                f"Αν ΟΧΙ, κάνε αμέσως επαναφορά κωδικού από τη σελίδα σύνδεσης: {app_url()}")
