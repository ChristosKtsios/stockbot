"""
Ειδήσεις: τίτλοι + σύνδεσμος προς την πηγή από δημόσια RSS (δεν αναδημοσιεύουμε κείμενα άρθρων).
"""
import os
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import pandas as pd

FEEDS = {
    "🇬🇷 Ελλάδα": [("Capital.gr", "https://www.capital.gr/api/tags/all/"),
                  ("Οικονομικός Ταχυδρόμος", "https://www.ot.gr/feed/"),
                  ("Ναυτεμπορική", "https://www.naftemporiki.gr/feed/")],
    "🌍 Διεθνή": [("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
                 ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
                 ("Yahoo Finance", "https://finance.yahoo.com/news/rssindex")],
    "🏦 Κεντρικές τράπεζες": [("ΕΚΤ", "https://www.ecb.europa.eu/rss/press.html"),
                             ("Fed", "https://www.federalreserve.gov/feeds/press_all.xml")],
}


def _text(el, *names):
    for n in names:
        x = el.find(n)
        if x is not None and (x.text or x.get("href")):
            return (x.text or x.get("href") or "").strip()
    return ""


def parse(xml: bytes, source: str) -> list[dict]:
    """RSS 2.0 ή Atom → [{title, url, source, when}]."""
    out = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return out
    ns = {"a": "http://www.w3.org/2005/Atom"}
    items = root.findall(".//item") or root.findall(".//a:entry", ns)
    for it in items:
        if it.tag == "item":
            title = _text(it, "title")
            url = _text(it, "link", "guid")
            when = _text(it, "pubDate", "{http://purl.org/dc/elements/1.1/}date")
        else:
            g = lambda n: it.find(f"a:{n}", ns)
            title = g("title").text if g("title") is not None else ""
            url = g("link").get("href", "") if g("link") is not None else ""
            when = (g("updated") if g("updated") is not None else g("published"))
            when = when.text if when is not None else ""
        title = re.sub(r"\s+", " ", re.sub("<[^>]+>", "", title or "")).strip()
        if not (title and url and url.startswith("http")):
            continue
        try:
            ts = parsedate_to_datetime(when) if when and "," in when else pd.Timestamp(when)
            ts = pd.Timestamp(ts).tz_convert("Europe/Athens").tz_localize(None) if pd.Timestamp(ts).tzinfo else pd.Timestamp(ts)
        except Exception:
            ts = None
        out.append(dict(title=title, url=url, source=source, when=ts))
    return out


def fetch(group: str, limit: int = 40) -> list[dict]:
    if os.getenv("DEMO") == "1":
        now = pd.Timestamp.now().floor("min")
        return [dict(title=f"Δοκιμαστική είδηση {i + 1} ({group})", url="https://example.com", source="Demo",
                     when=now - pd.Timedelta(minutes=17 * i)) for i in range(8)]
    import requests
    items = []
    for name, url in FEEDS.get(group, []):
        try:
            r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 (stockbot news reader)"})
            if r.ok:
                items += parse(r.content, name)[:25]
        except Exception:
            continue
    items.sort(key=lambda x: x["when"] or pd.Timestamp(0), reverse=True)
    return items[:limit]
