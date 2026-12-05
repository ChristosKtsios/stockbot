"""
Οικονομικό ημερολόγιο: αποφάσεις επιτοκίων ΕΚΤ και Fed (επίσημα χρονοδιαγράμματα).
Ελέγχθηκε: 03/12/2026 – ecb.europa.eu (Governing Council) · federalreserve.gov (αναθεωρημένο FOMC 2027, 12/11/2026).
Ενημέρωσε τη λίστα όταν οι τράπεζες ανακοινώνουν νέο έτος.
"""
from datetime import date

CHECKED = "03/12/2026"
EVENTS = [
    # ΕΚΤ: ημέρα απόφασης (2η ημέρα συνεδρίασης) + συνέντευξη Τύπου, 14:15 / 14:45 ώρα Φρανκφούρτης
    *[(date.fromisoformat(d), "🇪🇺 ΕΚΤ", "Απόφαση επιτοκίων & συνέντευξη Τύπου", "15:15 ώρα Ελλάδας",
       "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html")
      for d in ("2026-12-17", "2027-02-04", "2027-03-18", "2027-04-29", "2027-06-10", "2027-07-22",
                "2027-09-09", "2027-10-28", "2027-12-16")],
    # Fed: ανακοίνωση τη 2η ημέρα, 14:00 ώρα Νέας Υόρκης
    *[(date.fromisoformat(d), "🇺🇸 Fed (FOMC)", "Απόφαση επιτοκίων & συνέντευξη Τύπου", "21:00 ώρα Ελλάδας",
       "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
      for d in ("2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28",
                "2027-09-15", "2027-11-17")],
    (date(2027, 10, 27), "🇺🇸 Fed (FOMC)", "Συνεδρίαση στρατηγικής – χωρίς απόφαση επιτοκίων", "",
     "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm"),
]


def upcoming(days: int = 90, today: date | None = None) -> list[tuple]:
    t = today or date.today()
    return sorted([e for e in EVENTS if 0 <= (e[0] - t).days <= days], key=lambda e: e[0])
