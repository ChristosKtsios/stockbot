"""Κρυπτονομίσματα: σύμβολα Yahoo της μορφής ΝΟΜΙΣΜΑ-ΒΑΣΗ, π.χ. BTC-EUR, ETH-USD (διαπραγμάτευση 24/7)."""
import re

QUOTES = ("EUR", "USD", "GBP", "USDT", "USDC")
_RX = re.compile(r"^[A-Z0-9]{2,12}-(" + "|".join(QUOTES) + r")$")

# γνωστά νομίσματα: αν ο χρήστης γράψει μόνο «BTC», ανοίγει το BTC-EUR
COINS = {**{"BTC": "Bitcoin", "ETH": "Ethereum"}, **{"SOL": "Solana", "XRP": "XRP", "ADA": "Cardano", "DOGE": "Dogecoin", "LTC": "Litecoin",
            "DOT": "Polkadot", "LINK": "Chainlink", "AVAX": "Avalanche"}}


def is_crypto(ticker: str) -> bool:
    return bool(_RX.match(ticker.upper()))
