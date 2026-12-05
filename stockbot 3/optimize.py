#!/usr/bin/env python3
"""
Βελτιστοποίηση με τον ΣΩΣΤΟ τρόπο (walk-forward)
================================================
1. Δοκιμάζει ~360 παραλλαγές κανόνων στα ΠΑΛΙΑ δεδομένα (train).
2. Διαλέγει την καλύτερη με βάση τον λόγο απόδοσης/ρίσκου (Sharpe).
3. Την κρίνει στα ΝΕΑ δεδομένα (test), που ο αλγόριθμος δεν «είδε» ποτέ.

Αν η παραλλαγή είναι καλή μόνο στο train, είναι υπερπροσαρμογή (overfitting)
και ΔΕΝ πρέπει να την υιοθετήσεις.

Χρήση:
  python optimize.py                               # προεπιλεγμένο καλάθι
  python optimize.py OPAP.AT ETE.AT MYTIL.AT       # δικές σου μετοχές
  python optimize.py --split 2018-01-01
"""
import argparse
import itertools

import pandas as pd

import analysis as A
from validate_basket import BASKET

GRID = dict(buy_th=[2, 3, 4, 5, 6], confirm=[1, 2, 3], atr_stop=[0, 2.0, 3.0, 4.0],
            exit_th=[-4, -2, 0], trend_filter=[False, True])


def run(data, params, start, end):
    rows = []
    for df, sc in data.values():
        s = sc.loc[start:end]
        if len(s) < 250:
            continue
        r = A.backtest(df, s, **params)
        rows.append(r)
    if not rows:
        return None
    m = lambda k: sum(r[k] for r in rows) / len(rows)
    return {"n": len(rows), "sharpe": m("sharpe"), "cagr": m("cagr"), "dd": m("max_dd"),
            "hold_sharpe": m("sharpe_hold"), "hold_cagr": m("cagr_hold"), "hold_dd": m("max_dd_hold")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("tickers", nargs="*", default=BASKET)
    p.add_argument("--split", default="2016-01-01", help="ημερομηνία που χωρίζει train / test")
    a = p.parse_args()

    print("Κατέβασμα δεδομένων…")
    data = {}
    for t in a.tickers:
        try:
            df, _ = A.get_data(t, "max")
            data[t] = (df, A.score_history_fast(df))
            print(f"  {t}: {df.index[0].date()} → {df.index[-1].date()}")
        except Exception as e:
            print(f"  {t}: σφάλμα – {e}")
    split = pd.Timestamp(a.split)
    tr_end = split - pd.Timedelta(days=1)

    rows = []
    keys = list(GRID)
    for vals in itertools.product(*GRID.values()):
        params = dict(zip(keys, vals))
        tr, te = run(data, params, None, tr_end), run(data, params, split, None)
        if tr and te:
            rows.append({**params, **{f"tr_{k}": v for k, v in tr.items()},
                         **{f"te_{k}": v for k, v in te.items()}})
    R = pd.DataFrame(rows)
    R.to_csv("optimize_results.csv", index=False)

    cur = dict(buy_th=A.BUY_THRESHOLD, confirm=A.CONFIRM_DAYS, atr_stop=A.ATR_STOP,
               exit_th=A.SELL_THRESHOLD, trend_filter=A.TREND_FILTER)
    best = R.sort_values("tr_sharpe", ascending=False).iloc[0]
    cur_row = R[(R[keys] == pd.Series(cur)).all(axis=1)].iloc[0]
    corr = R.tr_sharpe.corr(R.te_sharpe, method="spearman")

    def line(label, r, pre="te_"):
        return (f"  {label:<26} Sharpe {r[pre+'sharpe']:.2f} | απόδοση/έτος {r[pre+'cagr']:+.1%} | "
                f"μέγ. πτώση {r[pre+'dd']:.0%}")

    print(f"\n{len(R)} παραλλαγές · train έως {tr_end.date()} · test από {split.date()}")
    print(f"Σταθερότητα (συσχέτιση train↔test): {corr:.2f}  "
          f"{'✅ καλή' if corr > 0.5 else '⚠️ χαμηλή – τα αποτελέσματα μάλλον είναι τύχη'}")
    print("\nΑποτελέσματα στο TEST (άγνωστα δεδομένα):")
    print(line("Τρέχουσες ρυθμίσεις", cur_row))
    print(line("Καλύτερη του train", best))
    print(f"  {'Αγορά & κράτηση':<26} Sharpe {best['te_hold_sharpe']:.2f} | "
          f"απόδοση/έτος {best['te_hold_cagr']:+.1%} | μέγ. πτώση {best['te_hold_dd']:.0%}")
    print("\nΚαλύτερη παραλλαγή του train:", {k: best[k] for k in keys})
    if best["te_sharpe"] > cur_row["te_sharpe"] + 0.05 and corr > 0.5:
        print("👉 Είναι καλύτερη και στο test. Μπορείς να αλλάξεις τις ρυθμίσεις στην αρχή του analysis.py.")
    else:
        print("👉 Δεν είναι ξεκάθαρα καλύτερη στο test. Κράτα τις τρέχουσες ρυθμίσεις.")
    print("\nΌλα τα αποτελέσματα: optimize_results.csv")


if __name__ == "__main__":
    main()
