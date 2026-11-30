#!/usr/bin/env python3
"""
Έλεγχος της μηχανής πρόγνωσης (έκδοση 3) στις ΔΙΚΕΣ ΣΟΥ μετοχές
===============================================================
Για κάθε μετοχή υπολογίζει, στο δικό της ιστορικό και με τους κανόνες που τρέχουν στην εφαρμογή:
  • πόσο συχνά η τιμή έπεσε μέσα στο εύρος 68% / 95%,
  • αν ο κίνδυνος πτώσης >10% προβλέφθηκε σωστά,
  • πώς πήγε η προτεινόμενη θέση έναντι της απλής κράτησης,
και στο τέλος το προτεινόμενο χαρτοφυλάκιο σε όλες μαζί.

Χρήση:
  python validate.py OPAP.AT ETE.AT EUROB.AT TPEIR.AT MTLN.AT PPC.AT ...
  python validate.py --period 10y AAPL MSFT ...
"""
import argparse

import pandas as pd

import forecast as F
import portfolio_engine as PE
import ranking as K
from validate_basket import BASKET


def main():
    p = argparse.ArgumentParser()
    p.add_argument("tickers", nargs="*", default=BASKET)
    p.add_argument("--period", default="10y")
    a = p.parse_args()
    print(f"Λήψη {len(a.tickers)} μετοχών ({a.period})…")
    data = K.fetch_many(a.tickers, a.period)
    rows = []
    for t, d in data.items():
        rel = F.reliability(d, years=50)
        bt = F.backtest_exposure(d)
        if rel:
            rows.append({"μετοχή": t, "έτη": rel["years"], "εντός 68%": rel["in68"], "εντός 95%": rel["in95"],
                         "κίνδυνος πρόβλ.": rel["risk_pred"], "κίνδυνος πραγμ.": rel["risk_real"], "AUC": rel["auc"],
                         "Sharpe θέσης": bt["sharpe"], "Sharpe κράτησης": bt["sharpe_hold"],
                         "μέγ.πτώση θέσης": bt["max_dd"], "μέγ.πτώση κράτησης": bt["max_dd_hold"], "αξιοπιστία": rel["grade"]})
    R = pd.DataFrame(rows)
    if R.empty:
        print("Δεν βρέθηκαν δεδομένα."); return
    pd.set_option("display.width", 250)
    print("\n" + R.round(3).to_string(index=False))
    print(f"\nΜΕΣΟΙ ΟΡΟΙ: εντός 68% {R['εντός 68%'].mean():.1%} (στόχος 68%) · εντός 95% {R['εντός 95%'].mean():.1%} (στόχος 95%)")
    print(f"  κίνδυνος πτώσης >10%: προβλέφθηκε {R['κίνδυνος πρόβλ.'].mean():.1%}, έγινε {R['κίνδυνος πραγμ.'].mean():.1%}")
    print(f"  Sharpe προτεινόμενης θέσης {R['Sharpe θέσης'].mean():.2f} vs κράτησης {R['Sharpe κράτησης'].mean():.2f} · "
          f"μέγ. πτώση {R['μέγ.πτώση θέσης'].mean():.0%} vs {R['μέγ.πτώση κράτησης'].mean():.0%}")
    if len(data) >= 6:
        sim = PE.simulate(data)
        s, b = PE.stats(sim["net"]), PE.stats(sim["bench"])
        print(f"\nΠΡΟΤΕΙΝΟΜΕΝΟ ΧΑΡΤΟΦΥΛΑΚΙΟ ({len(data)} μετοχές, {s['years']:.1f} έτη): "
              f"απόδοση {s['cagr']:+.1%}/έτος, Sharpe {s['sharpe']:.2f}, μέγ. πτώση {s['max_dd']:.0%}  |  "
              f"ίσα βάρη: {b['cagr']:+.1%}, Sharpe {b['sharpe']:.2f}, μέγ. πτώση {b['max_dd']:.0%}")
        print("  (μεροληψία επιβίωσης: οι μετοχές που δίνεις σήμερα είναι όσες «επέζησαν»· τα νούμερα είναι αισιόδοξα)")
    R.to_csv("validation_results.csv", index=False)
    print("\nΑναλυτικά: validation_results.csv")


if __name__ == "__main__":
    main()
