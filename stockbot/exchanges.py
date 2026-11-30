"""Χρηματιστήρια που υποστηρίζει το Yahoo Finance: επίθημα συμβόλου, ζώνη ώρας, ώρα κλεισίματος."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Exchange:
    name: str
    country: str
    suffix: str      # π.χ. ".AT" – κενό για ΗΠΑ
    tz: str
    close: tuple     # (ώρα, λεπτά) τοπική ώρα κλεισίματος
    example: str
    region: str = ""          # κωδικός περιοχής Yahoo screener
    codes: tuple = ()         # κωδικοί αγοράς Yahoo screener


EXCHANGES = [
    # Ευρώπη
    Exchange("Χρηματιστήριο Αθηνών", "🇬🇷 Ελλάδα", ".AT", "Europe/Athens", (17, 20), "OPAP.AT", "gr", ("ATH",)),
    Exchange("London Stock Exchange", "🇬🇧 Ην. Βασίλειο", ".L", "Europe/London", (16, 35), "HSBA.L", "gb", ("LSE",)),
    Exchange("XETRA / Φρανκφούρτη", "🇩🇪 Γερμανία", ".DE", "Europe/Berlin", (17, 35), "SAP.DE", "de", ("GER",)),
    Exchange("Euronext Παρίσι", "🇫🇷 Γαλλία", ".PA", "Europe/Paris", (17, 35), "MC.PA", "fr", ("PAR",)),
    Exchange("Euronext Άμστερνταμ", "🇳🇱 Ολλανδία", ".AS", "Europe/Amsterdam", (17, 35), "ASML.AS", "nl", ("AMS",)),
    Exchange("Euronext Βρυξέλλες", "🇧🇪 Βέλγιο", ".BR", "Europe/Brussels", (17, 35), "ABI.BR", "be", ("BRU",)),
    Exchange("Euronext Λισαβόνα", "🇵🇹 Πορτογαλία", ".LS", "Europe/Lisbon", (16, 35), "EDP.LS", "pt", ("LIS",)),
    Exchange("Borsa Italiana (Μιλάνο)", "🇮🇹 Ιταλία", ".MI", "Europe/Rome", (17, 35), "ENI.MI", "it", ("MIL",)),
    Exchange("Bolsa de Madrid", "🇪🇸 Ισπανία", ".MC", "Europe/Madrid", (17, 35), "SAN.MC", "es", ("MCE",)),
    Exchange("SIX Swiss Exchange", "🇨🇭 Ελβετία", ".SW", "Europe/Zurich", (17, 30), "NESN.SW", "ch", ("EBS",)),
    Exchange("Wiener Börse", "🇦🇹 Αυστρία", ".VI", "Europe/Vienna", (17, 35), "OMV.VI", "at", ("VIE",)),
    Exchange("Nasdaq Στοκχόλμη", "🇸🇪 Σουηδία", ".ST", "Europe/Stockholm", (17, 30), "VOLV-B.ST", "se", ("STO",)),
    Exchange("Oslo Børs", "🇳🇴 Νορβηγία", ".OL", "Europe/Oslo", (16, 25), "EQNR.OL", "no", ("OSL",)),
    Exchange("Nasdaq Κοπεγχάγη", "🇩🇰 Δανία", ".CO", "Europe/Copenhagen", (17, 0), "NOVO-B.CO", "dk", ("CPH",)),
    Exchange("Nasdaq Ελσίνκι", "🇫🇮 Φινλανδία", ".HE", "Europe/Helsinki", (18, 30), "NOKIA.HE", "fi", ("HEL",)),
    Exchange("Χρηματιστήριο Βαρσοβίας", "🇵🇱 Πολωνία", ".WA", "Europe/Warsaw", (17, 5), "PKO.WA", "pl", ("WSE",)),
    Exchange("Borsa Istanbul", "🇹🇷 Τουρκία", ".IS", "Europe/Istanbul", (18, 10), "THYAO.IS", "tr", ("IST",)),
    # Αμερική
    Exchange("NYSE / NASDAQ", "🇺🇸 ΗΠΑ", "", "America/New_York", (16, 0), "AAPL", "us", ("NMS", "NYQ")),
    Exchange("Toronto Stock Exchange", "🇨🇦 Καναδάς", ".TO", "America/Toronto", (16, 0), "SHOP.TO", "ca", ("TOR",)),
    Exchange("B3 Σάο Πάολο", "🇧🇷 Βραζιλία", ".SA", "America/Sao_Paulo", (17, 0), "PETR4.SA", "br", ("SAO",)),
    Exchange("Bolsa Mexicana", "🇲🇽 Μεξικό", ".MX", "America/Mexico_City", (15, 0), "WALMEX.MX", "mx", ("MEX",)),
    # Ασία – Ωκεανία – Αφρική
    Exchange("Tokyo Stock Exchange", "🇯🇵 Ιαπωνία", ".T", "Asia/Tokyo", (15, 30), "7203.T", "jp", ("JPX",)),
    Exchange("Hong Kong Exchange", "🇭🇰 Χονγκ Κονγκ", ".HK", "Asia/Hong_Kong", (16, 10), "0700.HK", "hk", ("HKG",)),
    Exchange("Shanghai Stock Exchange", "🇨🇳 Κίνα", ".SS", "Asia/Shanghai", (15, 0), "600519.SS", "cn", ("SHH",)),
    Exchange("Shenzhen Stock Exchange", "🇨🇳 Κίνα", ".SZ", "Asia/Shanghai", (15, 0), "000858.SZ", "cn", ("SHZ",)),
    Exchange("Taiwan Stock Exchange", "🇹🇼 Ταϊβάν", ".TW", "Asia/Taipei", (13, 30), "2330.TW", "tw", ("TAI",)),
    Exchange("Korea Exchange", "🇰🇷 Ν. Κορέα", ".KS", "Asia/Seoul", (15, 30), "005930.KS", "kr", ("KSC",)),
    Exchange("NSE Ινδίας", "🇮🇳 Ινδία", ".NS", "Asia/Kolkata", (15, 30), "RELIANCE.NS", "in", ("NSI",)),
    Exchange("BSE Ινδίας", "🇮🇳 Ινδία", ".BO", "Asia/Kolkata", (15, 30), "RELIANCE.BO", "in", ("BSE",)),
    Exchange("Singapore Exchange", "🇸🇬 Σιγκαπούρη", ".SI", "Asia/Singapore", (17, 0), "D05.SI", "sg", ("SES",)),
    Exchange("Australian Securities Exchange", "🇦🇺 Αυστραλία", ".AX", "Australia/Sydney", (16, 10), "BHP.AX", "au", ("ASX",)),
    Exchange("Tel Aviv Stock Exchange", "🇮🇱 Ισραήλ", ".TA", "Asia/Jerusalem", (17, 25), "TEVA.TA", "il", ("TLV",)),
    Exchange("Saudi Exchange (Tadawul)", "🇸🇦 Σ. Αραβία", ".SR", "Asia/Riyadh", (15, 0), "2222.SR", "sa", ("SAU",)),
    Exchange("Johannesburg Stock Exchange", "🇿🇦 Ν. Αφρική", ".JO", "Africa/Johannesburg", (17, 0), "NPN.JO", "za", ("JNB",)),
    # Περισσότερες αγορές (υποστηρίζονται από το Yahoo Finance)
    Exchange("Euronext Dublin", "🇮🇪 Ιρλανδία", ".IR", "Europe/Dublin", (16, 30), "KRZ.IR", "ie", ("ISE",)),
    Exchange("Nasdaq Ισλανδίας", "🇮🇸 Ισλανδία", ".IC", "Atlantic/Reykjavik", (15, 30), "MAREL.IC", "is", ("ICE",)),
    Exchange("Χρηματιστήριο Πράγας", "🇨🇿 Τσεχία", ".PR", "Europe/Prague", (16, 25), "CEZ.PR", "cz", ("PRA",)),
    Exchange("Χρηματιστήριο Βουδαπέστης", "🇭🇺 Ουγγαρία", ".BD", "Europe/Budapest", (17, 0), "OTP.BD", "hu", ("BUD",)),
    Exchange("Χρηματιστήριο Βουκουρεστίου", "🇷🇴 Ρουμανία", ".RO", "Europe/Bucharest", (17, 45), "TLV.RO", "ro", ("BVB",)),
    Exchange("Nasdaq Ταλίν", "🇪🇪 Εσθονία", ".TL", "Europe/Tallinn", (16, 0), "LHV1T.TL", "ee", ("TAL",)),
    Exchange("Nasdaq Ρίγα", "🇱🇻 Λετονία", ".RG", "Europe/Riga", (16, 0), "GRD1R.RG", "lv", ("RIS",)),
    Exchange("Nasdaq Βίλνιους", "🇱🇹 Λιθουανία", ".VS", "Europe/Vilnius", (16, 0), "IGN1L.VS", "lt", ("LIT",)),
    Exchange("Bolsa de Buenos Aires", "🇦🇷 Αργεντινή", ".BA", "America/Argentina/Buenos_Aires", (17, 0), "GGAL.BA", "ar", ("BUE",)),
    Exchange("Bolsa de Santiago", "🇨🇱 Χιλή", ".SN", "America/Santiago", (16, 0), "SQM-B.SN", "cl", ("SGO",)),
    Exchange("Bolsa de Colombia", "🇨🇴 Κολομβία", ".CL", "America/Bogota", (16, 0), "ECOPETROL.CL", "co", ("BVC",)),
    Exchange("Taipei Exchange (OTC)", "🇹🇼 Ταϊβάν", ".TWO", "Asia/Taipei", (13, 30), "6488.TWO", "tw", ("TWO",)),
    Exchange("Bursa Malaysia", "🇲🇾 Μαλαισία", ".KL", "Asia/Kuala_Lumpur", (17, 0), "1155.KL", "my", ("KLS",)),
    Exchange("Indonesia Stock Exchange", "🇮🇩 Ινδονησία", ".JK", "Asia/Jakarta", (16, 0), "BBCA.JK", "id", ("JKT",)),
    Exchange("Stock Exchange of Thailand", "🇹🇭 Ταϊλάνδη", ".BK", "Asia/Bangkok", (16, 30), "PTT.BK", "th", ("SET",)),
    Exchange("Philippine Stock Exchange", "🇵🇭 Φιλιππίνες", ".PS", "Asia/Manila", (15, 0), "SM.PS", "ph", ("PHS",)),
    Exchange("Ho Chi Minh Stock Exchange", "🇻🇳 Βιετνάμ", ".VN", "Asia/Ho_Chi_Minh", (15, 0), "VCB.VN", "vn", ("VSE",)),
    Exchange("Pakistan Stock Exchange", "🇵🇰 Πακιστάν", ".KA", "Asia/Karachi", (15, 30), "OGDC.KA", "pk", ("KAR",)),
    Exchange("NZX", "🇳🇿 Ν. Ζηλανδία", ".NZ", "Pacific/Auckland", (16, 45), "FPH.NZ", "nz", ("NZE",)),
    Exchange("Dubai Financial Market", "🇦🇪 Ηνωμ. Αραβικά Εμιράτα", ".AE", "Asia/Dubai", (15, 0), "EMAAR.AE", "ae", ("DFM",)),
    Exchange("Qatar Stock Exchange", "🇶🇦 Κατάρ", ".QA", "Asia/Qatar", (13, 15), "QNBK.QA", "qa", ("DOH",)),
    Exchange("Boursa Kuwait", "🇰🇼 Κουβέιτ", ".KW", "Asia/Kuwait", (12, 40), "NBK.KW", "kw", ("KUW",)),
    Exchange("Egyptian Exchange", "🇪🇬 Αίγυπτος", ".CA", "Africa/Cairo", (14, 30), "COMI.CA", "eg", ("CAI",)),
]

US = next(e for e in EXCHANGES if e.suffix == "")


CRYPTO = Exchange("Κρυπτονομίσματα (24/7)", "🪙 Κρύπτο", "-EUR", "UTC", (23, 59), "BTC-EUR", "", ())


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


def label(e: Exchange) -> str:
    return f"{e.country} – {e.name}" + (f" ({e.suffix})" if e.suffix else "")
