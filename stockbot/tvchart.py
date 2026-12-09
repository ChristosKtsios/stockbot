"""Διάγραμμα TradingView (δωρεάν widget «Advanced Real-Time Chart»), όπως στο Capital.gr.

Τα δεδομένα του διαγράμματος έρχονται από την TradingView· εμείς δίνουμε μόνο το σύμβολο.
"""
import json

# κατάληξη Yahoo → χρηματιστήριο TradingView
SUFFIX = {
    ".AT": "ATHEX", ".L": "LSE", ".DE": "XETR", ".F": "FWB", ".PA": "EURONEXT", ".AS": "EURONEXT",
    ".BR": "EURONEXT", ".LS": "EURONEXT", ".MI": "MIL", ".MC": "BME", ".SW": "SIX", ".ST": "OMXSTO",
    ".CO": "OMXCOP", ".HE": "OMXHEX", ".OL": "OSL", ".VI": "VIE", ".WA": "GPW", ".IS": "BIST",
    ".TO": "TSX", ".HK": "HKEX", ".T": "TSE", ".AX": "ASX",
}
# δείκτες, εμπορεύματα κ.λπ. (Yahoo → TradingView)
SPECIAL = {
    "^GSPC": "SP:SPX", "^DJI": "DJ:DJI", "^IXIC": "NASDAQ:IXIC", "^NDX": "NASDAQ:NDX", "^RUT": "TVC:RUT",
    "^VIX": "TVC:VIX", "^GDAXI": "XETR:DAX", "^FTSE": "TVC:UKX", "^FCHI": "EURONEXT:PX1", "^STOXX50E": "TVC:SX5E",
    "^N225": "TVC:NI225", "^HSI": "TVC:HSI", "^IBEX": "BME:IBC", "FTSEMIB.MI": "TVC:FTSEMIB",
    "GD.AT": "ATHEX:GD", "FTSE.AT": "ATHEX:FTSE", "^TNX": "TVC:TNX",
    "GC=F": "COMEX:GC1!", "SI=F": "COMEX:SI1!", "CL=F": "NYMEX:CL1!", "BZ=F": "NYMEX:BB1!", "NG=F": "NYMEX:NG1!",
    "HG=F": "COMEX:HG1!", "ZW=F": "CBOT:ZW1!", "ZC=F": "CBOT:ZC1!",
}


def symbol(yahoo: str) -> str:
    """Σύμβολο Yahoo (π.χ. BELA.AT, BTC-EUR, EURUSD=X) → σύμβολο TradingView (ATHEX:BELA …)."""
    t = yahoo.strip().upper()
    if t in SPECIAL:
        return SPECIAL[t]
    if t.endswith("=X"):                                  # νομίσματα
        return "FX_IDC:" + t[:-2]
    if "-" in t and t.split("-")[-1] in ("USD", "EUR", "GBP", "USDT", "BTC"):   # κρυπτονομίσματα
        base, q = t.rsplit("-", 1)
        return "CRYPTO:" + base + q if q in ("USD", "EUR") else "BINANCE:" + base + q
    for suf, ex in SUFFIX.items():
        if t.endswith(suf):
            return f"{ex}:{t[: -len(suf)].replace('-', '_')}"
    return t.replace("-", ".")                             # ΗΠΑ (π.χ. BRK-B → BRK.B)· η TradingView βρίσκει το χρηματιστήριο


def html(yahoo: str, height: int = 760, interval: str = "D") -> str:
    cfg = {
        "autosize": False, "width": "100%", "height": height, "symbol": symbol(yahoo), "interval": interval,
        "timezone": "Europe/Athens",
        "theme": "light", "style": "1", "locale": "en", "allow_symbol_change": True,
        "hide_side_toolbar": False, "hide_top_toolbar": False, "hide_legend": False, "withdateranges": True,
        "save_image": True, "details": False, "calendar": False, "studies": [],
        "support_host": "https://www.tradingview.com",
    }
    return f"""<style>html,body{{margin:0;padding:0}}</style>
<div class="tradingview-widget-container" style="width:100%">
  <div class="tradingview-widget-container__widget" style="height:{height}px;width:100%"></div>
  <div class="tradingview-widget-copyright" style="font:12px sans-serif;color:#777"><a href="https://www.tradingview.com/"
   rel="noopener nofollow" target="_blank">charts by TradingView</a></div>
  <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
  {json.dumps(cfg)}
  </script>
</div>"""
