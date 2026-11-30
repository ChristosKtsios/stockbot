"""Αποστολή ειδοποιήσεων στο κινητό: ntfy (push, Android/iOS) και Telegram."""
import os

import requests

NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh")


def send_ntfy(topic: str, title: str, message: str, priority: str = "default", tags: str = "chart_with_upwards_trend",
              click: str = "") -> bool:
    if not topic:
        return False
    headers = {"Title": title.encode("utf-8"), "Priority": priority, "Tags": tags}
    if click:
        headers["Click"] = click
    try:
        r = requests.post(f"{NTFY_SERVER.rstrip('/')}/{topic}", data=message.encode("utf-8"), headers=headers, timeout=15)
        return r.ok
    except Exception:
        return False


def send_telegram(chat_id: str, text: str, token: str | None = None) -> bool:
    token = token or os.getenv("TELEGRAM_TOKEN", "")
    if not (token and chat_id):
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat_id, "text": text[:4000]}, timeout=15)
        return r.ok
    except Exception:
        return False


def send_all(settings: dict, title: str, text: str, priority: str = "default") -> list[str]:
    """settings: {'ntfy_topic':..., 'telegram_chat_id':...}. Επιστρέφει τα κανάλια που πέτυχαν."""
    ok = []
    if send_ntfy(settings.get("ntfy_topic", ""), title, text, priority, click=os.getenv("APP_URL", "")):
        ok.append("ntfy")
    if send_telegram(settings.get("telegram_chat_id", ""), f"{title}\n\n{text}"):
        ok.append("telegram")
    return ok
