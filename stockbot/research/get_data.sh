#!/usr/bin/env bash
# Κατεβάζει τα δημόσια δεδομένα που χρησιμοποιήθηκαν στην έρευνα (θέλει git και curl).
set -e
R=${R:-$HOME/stockbot_data}; mkdir -p "$R/realdata" "$R/data_src"
for t in AAPL ACN ADBE CRM DELL GOOG INTU LRCX META MSFT NFLX NVDA QCOM RMD SAP TSLA TSM UBER; do
  curl -s -o "$R/realdata/$t.csv" "https://media.githubusercontent.com/media/Pubmarks/datasets/main/data/stocks/$t/ohlcv.csv"
done
curl -s -o "$R/realdata/SPX.csv" https://raw.githubusercontent.com/vijinho/sp500/master/csv/sp500.csv
cd "$R/data_src"
git clone -q --depth 1 https://github.com/mementum/backtrader.git bt
git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/QuantConnect/Lean.git lean
cd lean && git sparse-checkout init --no-cone && git sparse-checkout set "Data/equity/usa/daily/*.zip" "Data/equity/usa/factor_files/*.csv" && git checkout -q HEAD
mkdir -p "$R/realdata/crypto" && cd "$R/data_src"
git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/coinmetrics/data.git coinmetrics
cd coinmetrics && git sparse-checkout init --no-cone && git sparse-checkout set csv/btc.csv csv/eth.csv && git checkout -q HEAD
cp csv/btc.csv csv/eth.csv "$R/realdata/crypto/"
echo "Έτοιμο. Όρισε R=$R στο data_lib.py και τρέξε: python build_panel.py && python evaluate.py && python models.py && python systems.py"
