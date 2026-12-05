"""Επίσημες ισοτιμίες αναφοράς της Ευρωπαϊκής Κεντρικής Τράπεζας (ΕΚΤ).

Δημοσιεύονται μία φορά την εργάσιμη, γύρω στις 16:00 ώρα Κεντρικής Ευρώπης.
Χρησιμοποιούνται (α) ως επίσημη τιμή αναφοράς και (β) για έλεγχο ότι η ζωντανή
τιμή της αγοράς (Yahoo) είναι λογική.
"""
import xml.etree.ElementTree as ET

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
NS = {"e": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
MAX_DIFF = 0.02      # πάνω από 2% διαφορά από την ΕΚΤ = ύποπτη τιμή


def parse(xml_text: str):
    """Επιστρέφει (ημερομηνία, {νόμισμα: μονάδες ανά 1 EUR}) με EUR = 1."""
    root = ET.fromstring(xml_text)
    day = root.find(".//e:Cube[@time]", NS)
    rates = {"EUR": 1.0}
    for c in day.findall("e:Cube", NS):
        rates[c.get("currency")] = float(c.get("rate"))
    return day.get("time"), rates


def fetch():
    """(ημερομηνία, ισοτιμίες) ή (None, {}) αν η ΕΚΤ δεν απαντά."""
    import requests
    try:
        r = requests.get(URL, timeout=8)
        r.raise_for_status()
        return parse(r.text)
    except Exception:
        return None, {}


def cross(rates: dict, b: str, q: str):
    """Πόσες μονάδες q κάνει 1 μονάδα b, με βάση την ΕΚΤ."""
    if b not in rates or q not in rates:
        return None
    return rates[q] / rates[b]


def check(live: float, official: float | None):
    """'ok' | 'suspect' | 'unknown' και η σχετική διαφορά."""
    if not official or not live:
        return "unknown", None
    d = live / official - 1
    return ("ok" if abs(d) <= MAX_DIFF else "suspect"), d
