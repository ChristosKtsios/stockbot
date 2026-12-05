"""
Κρυπτονομίσματα
===============
Σύμβολα Yahoo της μορφής ΝΟΜΙΣΜΑ-ΒΑΣΗ, π.χ. BTC-EUR, ETH-USD.
Διαπραγματεύονται 24 ώρες, 7 ημέρες την εβδομάδα → ετησιοποίηση με 365 ημέρες.

Τι δείχνει η έρευνα (research/crypto_research.py, RESEARCH.md §16):
  • Εύρος 20 ημερών: χρειάζονται φαρδύτερα, ασύμμετρα όρια από τις μετοχές (παχιές ουρές).
  • Κίνδυνος πτώσης >10%: το μοντέλο μετοχών είναι σωστά βαθμονομημένο και στα κρύπτο,
    αλλά ξεχωρίζει αδύναμα (AUC ~0,57).
  • Θέση: στόχος ρίσκου 2× του προφίλ (π.χ. 40%) ΚΑΙ μόνο όταν η τιμή είναι πάνω από τον ΚΜΟ 200.
    BTC/ETH 2020–2026: μέγιστη πτώση −43% / −31% αντί −77% / −79% της κράτησης.
  • Ελέγχθηκαν ΜΟΝΟ τα BTC και ETH. Τα υπόλοιπα νομίσματα έχουν πολύ μεγαλύτερο ρίσκο αποτυχίας.
"""
import json
import re
from pathlib import Path

ANN = 365
TV_MULT = 2.0
TREND_N = 200
_P = json.loads((Path(__file__).parent / "research" / "crypto_params.json").read_text()) \
    if (Path(__file__).parent / "research" / "crypto_params.json").exists() else {}
RANGE_Q = _P.get("range_q_crypto", [-2.243, -0.894, 1.368, 3.508])
QUOTES = ("EUR", "USD", "GBP", "USDT", "USDC")
_RX = re.compile(r"^[A-Z0-9]{2,12}-(" + "|".join(QUOTES) + r")$")

TESTED = {"BTC": "Bitcoin", "ETH": "Ethereum"}
UNTESTED = {"SOL": "Solana", "XRP": "XRP", "ADA": "Cardano", "DOGE": "Dogecoin", "LTC": "Litecoin",
            "DOT": "Polkadot", "LINK": "Chainlink", "AVAX": "Avalanche"}


def is_crypto(ticker: str) -> bool:
    return bool(_RX.match(ticker.upper()))


def quote_ccy(ticker: str) -> str:
    q = ticker.upper().rsplit("-", 1)[1]
    return "USD" if q in ("USDT", "USDC") else q


def coin(ticker: str) -> str:
    return ticker.upper().rsplit("-", 1)[0]


def tested(ticker: str) -> bool:
    return coin(ticker) in TESTED


def is_24_7(index) -> bool:
    """Δεδομένα με Σαββατοκύριακα → αγορά 24/7 (κρύπτο)."""
    tail = index[-120:]
    return len(tail) >= 20 and (tail.dayofweek >= 5).mean() > 0.15
