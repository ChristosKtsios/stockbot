#!/usr/bin/env python3
"""Ανάλυση από τον υπολογιστή (γραμμή εντολών).
  python bot.py                  # σε ρωτάει ποια μετοχή
  python bot.py OPAP.AT AAPL     # απευθείας
  python bot.py OPAP.AT --backtest
"""
import argparse
import analysis as A


def resolve(q: str) -> str | None:
    if q.isupper() or "." in q:
        return q.upper()
    res = A.search_ticker(q)
    if not res:
        return q.upper()
    for i, (s, n, e) in enumerate(res, 1):
        print(f"  {i}. {s:<12} {n} [{e}]")
    c = input("Διάλεξε αριθμό: ").strip()
    return res[int(c) - 1][0] if c.isdigit() and 1 <= int(c) <= len(res) else None


def run(t: str, bt: bool) -> None:
    try:
        df, name = A.get_data(t, "5y" if bt else A.PERIOD)
        print(A.report(t, df, name, bt))
    except Exception as e:
        print(f"❌ {e}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("tickers", nargs="*")
    p.add_argument("--backtest", action="store_true")
    a = p.parse_args()
    if a.tickers:
        for t in a.tickers:
            run(t.upper(), a.backtest)
        return
    print("📈 Γράψε σύμβολο (OPAP.AT) ή όνομα εταιρείας. 'q' για έξοδο.")
    while (q := input("\nΜετοχή > ").strip()).lower() not in {"q", "quit", "exit"}:
        if q and (t := resolve(q)):
            run(t, a.backtest)


if __name__ == "__main__":
    main()
