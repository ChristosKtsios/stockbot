"""Χρηματιστήρια που υποστηρίζει το Yahoo Finance: επίθημα συμβόλου, ζώνη ώρας, ώρα κλεισίματος."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Exchange:
    name: str
    country: str
    suffix: str      # π.χ. ".AT" – κενό για ΗΠΑ
    tz: str
    close: tuple     # (ώρα, λεπτά) τοπική ώρα κλεισίματος


EXCHANGES = [
    # Ευρώπη
    Exchange("Χρηματιστήριο Αθηνών", "🇬🇷 Ελλάδα", ".AT", "Europe/Athens", (17, 20)),
    Exchange("London Stock Exchange", "🇬🇧 Ην. Βασίλειο", ".L", "Europe/London", (16, 35)),
    Exchange("XETRA / Φρανκφούρτη", "🇩🇪 Γερμανία", ".DE", "Europe/Berlin", (17, 35)),
    Exchange("Euronext Παρίσι", "🇫🇷 Γαλλία", ".PA", "Europe/Paris", (17, 35)),
    Exchange("Euronext Άμστερνταμ", "🇳🇱 Ολλανδία", ".AS", "Europe/Amsterdam", (17, 35)),
    Exchange("Euronext Βρυξέλλες", "🇧🇪 Βέλγιο", ".BR", "Europe/Brussels", (17, 35)),
    Exchange("Euronext Λισαβόνα", "🇵🇹 Πορτογαλία", ".LS", "Europe/Lisbon", (16, 35)),
    Exchange("Borsa Italiana (Μιλάνο)", "🇮🇹 Ιταλία", ".MI", "Europe/Rome", (17, 35)),
    Exchange("Bolsa de Madrid", "🇪🇸 Ισπανία", ".MC", "Europe/Madrid", (17, 35)),
    Exchange("SIX Swiss Exchange", "🇨🇭 Ελβετία", ".SW", "Europe/Zurich", (17, 30)),
    Exchange("Wiener Börse", "🇦🇹 Αυστρία", ".VI", "Europe/Vienna", (17, 35)),
    Exchange("Nasdaq Στοκχόλμη", "🇸🇪 Σουηδία", ".ST", "Europe/Stockholm", (17, 30)),
    Exchange("Oslo Børs", "🇳🇴 Νορβηγία", ".OL", "Europe/Oslo", (16, 25)),
    Exchange("Nasdaq Κοπεγχάγη", "🇩🇰 Δανία", ".CO", "Europe/Copenhagen", (17, 0)),
    Exchange("Nasdaq Ελσίνκι", "🇫🇮 Φινλανδία", ".HE", "Europe/Helsinki", (18, 30)),
    Exchange("Χρηματιστήριο Βαρσοβίας", "🇵🇱 Πολωνία", ".WA", "Europe/Warsaw", (17, 5)),
    Exchange("Borsa Istanbul", "🇹🇷 Τουρκία", ".IS", "Europe/Istanbul", (18, 10)),
    # Αμερική
    Exchange("NYSE / NASDAQ", "🇺🇸 ΗΠΑ", "", "America/New_York", (16, 0)),
    Exchange("Toronto Stock Exchange", "🇨🇦 Καναδάς", ".TO", "America/Toronto", (16, 0)),
    Exchange("B3 Σάο Πάολο", "🇧🇷 Βραζιλία", ".SA", "America/Sao_Paulo", (17, 0)),
    Exchange("Bolsa Mexicana", "🇲🇽 Μεξικό", ".MX", "America/Mexico_City", (15, 0)),
    # Ασία – Ωκεανία – Αφρική
    Exchange("Tokyo Stock Exchange", "🇯🇵 Ιαπωνία", ".T", "Asia/Tokyo", (15, 30)),
    Exchange("Hong Kong Exchange", "🇭🇰 Χονγκ Κονγκ", ".HK", "Asia/Hong_Kong", (16, 10)),
    Exchange("Shanghai Stock Exchange", "🇨🇳 Κίνα", ".SS", "Asia/Shanghai", (15, 0)),
    Exchange("Shenzhen Stock Exchange", "🇨🇳 Κίνα", ".SZ", "Asia/Shanghai", (15, 0)),
    Exchange("Taiwan Stock Exchange", "🇹🇼 Ταϊβάν", ".TW", "Asia/Taipei", (13, 30)),
    Exchange("Korea Exchange", "🇰🇷 Ν. Κορέα", ".KS", "Asia/Seoul", (15, 30)),
    Exchange("NSE Ινδίας", "🇮🇳 Ινδία", ".NS", "Asia/Kolkata", (15, 30)),
    Exchange("BSE Ινδίας", "🇮🇳 Ινδία", ".BO", "Asia/Kolkata", (15, 30)),
    Exchange("Singapore Exchange", "🇸🇬 Σιγκαπούρη", ".SI", "Asia/Singapore", (17, 0)),
    Exchange("Australian Securities Exchange", "🇦🇺 Αυστραλία", ".AX", "Australia/Sydney", (16, 10)),
    Exchange("Tel Aviv Stock Exchange", "🇮🇱 Ισραήλ", ".TA", "Asia/Jerusalem", (17, 25)),
    Exchange("Saudi Exchange (Tadawul)", "🇸🇦 Σ. Αραβία", ".SR", "Asia/Riyadh", (15, 0)),
    Exchange("Johannesburg Stock Exchange", "🇿🇦 Ν. Αφρική", ".JO", "Africa/Johannesburg", (17, 0)),
    # Περισσότερες αγορές (υποστηρίζονται από το Yahoo Finance)
    Exchange("Euronext Dublin", "🇮🇪 Ιρλανδία", ".IR", "Europe/Dublin", (16, 30)),
    Exchange("Nasdaq Ισλανδίας", "🇮🇸 Ισλανδία", ".IC", "Atlantic/Reykjavik", (15, 30)),
    Exchange("Χρηματιστήριο Πράγας", "🇨🇿 Τσεχία", ".PR", "Europe/Prague", (16, 25)),
    Exchange("Χρηματιστήριο Βουδαπέστης", "🇭🇺 Ουγγαρία", ".BD", "Europe/Budapest", (17, 0)),
    Exchange("Χρηματιστήριο Βουκουρεστίου", "🇷🇴 Ρουμανία", ".RO", "Europe/Bucharest", (17, 45)),
    Exchange("Nasdaq Ταλίν", "🇪🇪 Εσθονία", ".TL", "Europe/Tallinn", (16, 0)),
    Exchange("Nasdaq Ρίγα", "🇱🇻 Λετονία", ".RG", "Europe/Riga", (16, 0)),
    Exchange("Nasdaq Βίλνιους", "🇱🇹 Λιθουανία", ".VS", "Europe/Vilnius", (16, 0)),
    Exchange("Bolsa de Buenos Aires", "🇦🇷 Αργεντινή", ".BA", "America/Argentina/Buenos_Aires", (17, 0)),
    Exchange("Bolsa de Santiago", "🇨🇱 Χιλή", ".SN", "America/Santiago", (16, 0)),
    Exchange("Bolsa de Colombia", "🇨🇴 Κολομβία", ".CL", "America/Bogota", (16, 0)),
    Exchange("Taipei Exchange (OTC)", "🇹🇼 Ταϊβάν", ".TWO", "Asia/Taipei", (13, 30)),
    Exchange("Bursa Malaysia", "🇲🇾 Μαλαισία", ".KL", "Asia/Kuala_Lumpur", (17, 0)),
    Exchange("Indonesia Stock Exchange", "🇮🇩 Ινδονησία", ".JK", "Asia/Jakarta", (16, 0)),
    Exchange("Stock Exchange of Thailand", "🇹🇭 Ταϊλάνδη", ".BK", "Asia/Bangkok", (16, 30)),
    Exchange("Philippine Stock Exchange", "🇵🇭 Φιλιππίνες", ".PS", "Asia/Manila", (15, 0)),
    Exchange("Ho Chi Minh Stock Exchange", "🇻🇳 Βιετνάμ", ".VN", "Asia/Ho_Chi_Minh", (15, 0)),
    Exchange("Pakistan Stock Exchange", "🇵🇰 Πακιστάν", ".KA", "Asia/Karachi", (15, 30)),
    Exchange("NZX", "🇳🇿 Ν. Ζηλανδία", ".NZ", "Pacific/Auckland", (16, 45)),
    Exchange("Dubai Financial Market", "🇦🇪 Ηνωμ. Αραβικά Εμιράτα", ".AE", "Asia/Dubai", (15, 0)),
    Exchange("Qatar Stock Exchange", "🇶🇦 Κατάρ", ".QA", "Asia/Qatar", (13, 15)),
    Exchange("Boursa Kuwait", "🇰🇼 Κουβέιτ", ".KW", "Asia/Kuwait", (12, 40)),
    Exchange("Egyptian Exchange", "🇪🇬 Αίγυπτος", ".CA", "Africa/Cairo", (14, 30)),
]

US = next(e for e in EXCHANGES if e.suffix == "")


CRYPTO = Exchange("Κρυπτονομίσματα (24/7)", "🪙 Κρύπτο", "-EUR", "UTC", (23, 59))


def exchange_of(ticker: str) -> Exchange:
    t = ticker.upper()
    import crypto
    if crypto.is_crypto(t):
        return CRYPTO          # η ημέρα κλείνει στις 00:00 UTC → το σημερινό κερί είναι πάντα μισό
    if "." in t:
        suf = "." + t.rsplit(".", 1)[1]
        for e in EXCHANGES:
            if e.suffix == suf:
                return e
    return US
