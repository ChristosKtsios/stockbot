"""Έτοιμες λίστες μετοχών για την κατάταξη (σύμβολα Yahoo Finance).
Οι συνθέσεις των δεικτών αλλάζουν – έλεγξε/συμπλήρωσε όποτε χρειάζεται."""

UNIVERSES = {
    "🇬🇷 Αθήνα – μεγάλες μετοχές": {
        "note": "Ενδεικτική λίστα μεγάλων μετοχών του Χρηματιστηρίου Αθηνών (βάση: FTSE/Athex Large Cap, 2026).",
        "tickers": ["EUROB.AT", "TPEIR.AT", "ETE.AT", "EEE.AT", "ALPHA.AT", "PPC.AT", "MTLN.AT", "BOCHGR.AT",
                    "MOH.AT", "GEKTERNA.AT", "HTO.AT", "BELA.AT", "ALWN.AT", "AIA.AT", "TITC.AT", "ELPE.AT",
                    "OPTIMA.AT", "CENER.AT", "AEGN.AT", "VIO.AT", "ELHA.AT", "LAMDA.AT", "QUEST.AT", "OTOEL.AT",
                    "EYDAP.AT"],
    },
    "🇺🇸 Dow Jones 30": {
        "note": "Σύνθεση μετά την αλλαγή της 29/6/2026 (Alphabet στη θέση της Verizon).",
        "tickers": ["MMM", "AXP", "AMGN", "AMZN", "AAPL", "BA", "CAT", "CVX", "CSCO", "KO", "DIS", "GS", "HD",
                    "HON", "IBM", "JNJ", "JPM", "MCD", "MRK", "MSFT", "NKE", "NVDA", "PG", "CRM", "SHW", "TRV",
                    "UNH", "GOOGL", "V", "WMT"],
    },
    "🇩🇪 DAX 40": {
        "note": "Σύνθεση Σεπτεμβρίου 2025.",
        "tickers": ["ADS.DE", "AIR.PA", "ALV.DE", "BAS.DE", "BAYN.DE", "BEI.DE", "BMW.DE", "BNR.DE", "CBK.DE",
                    "CON.DE", "DTG.DE", "DBK.DE", "DB1.DE", "DHL.DE", "DTE.DE", "EOAN.DE", "FRE.DE", "FME.DE",
                    "G1A.DE", "HNR1.DE", "HEI.DE", "HEN3.DE", "IFX.DE", "MBG.DE", "MRK.DE", "MTX.DE", "MUV2.DE",
                    "PAH3.DE", "QIA.DE", "RHM.DE", "RWE.DE", "SAP.DE", "G24.DE", "SIE.DE", "ENR.DE", "SHL.DE",
                    "SY1.DE", "VOW3.DE", "VNA.DE", "ZAL.DE"],
    },
    "🇪🇺 Euro Stoxx 50": {
        "note": "Σύνθεση Σεπτεμβρίου 2025.",
        "tickers": ["ADS.DE", "ADYEN.AS", "AD.AS", "AI.PA", "AIR.PA", "ALV.DE", "ABI.BR", "ARGX.BR", "ASML.AS",
                    "CS.PA", "BAS.DE", "BAYN.DE", "BBVA.MC", "SAN.MC", "BMW.DE", "BNP.PA", "BN.PA", "DBK.DE",
                    "DB1.DE", "DHL.DE", "DTE.DE", "ENEL.MI", "ENI.MI", "EL.PA", "RACE.MI", "RMS.PA", "IBE.MC",
                    "ITX.MC", "IFX.DE", "INGA.AS", "ISP.MI", "OR.PA", "MC.PA", "MBG.DE", "MUV2.DE", "NDA-FI.HE",
                    "PRX.AS", "RHM.DE", "SAF.PA", "SGO.PA", "SAN.PA", "SAP.DE", "SU.PA", "SIE.DE", "ENR.DE",
                    "TTE.PA", "DG.PA", "UCG.MI", "VOW.DE", "WKL.AS"],
    },
}
