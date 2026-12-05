"""Γράφημα PNG για το Telegram (τιμή, μέσοι, Bollinger, σήματα, RSI)."""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import analysis as A

UP, DOWN, INK, MUTED = "#1a9850", "#d73027", "#222222", "#888888"


def chart_png(ticker: str, df: pd.DataFrame, days: int = 250) -> bytes:
    scores = A.score_history_fast(df, start=max(A.WARMUP, len(df) - days))
    d = df.loc[scores.index]
    sig = A.signal_series(df, scores)
    buys = sig[(sig == 1) & (sig.shift(1) != 1)].index
    sells = sig[(sig == -1) & (sig.shift(1) != -1)].index

    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True,
                                  gridspec_kw={"height_ratios": [3, 1]})
    ax.fill_between(d.index, d["BB_low"], d["BB_up"], color="#cccccc", alpha=0.35, label="Bollinger")
    ax.plot(d.index, d["Close"], color=INK, lw=1.4, label="Τιμή")
    ax.plot(d.index, d["SMA50"], color="#4575b4", lw=1, label="SMA50")
    ax.plot(d.index, d["SMA200"], color="#f46d43", lw=1, label="SMA200")
    ax.scatter(buys, d.loc[buys, "Close"], marker="^", s=90, color=UP, zorder=5, label="Σήμα αγοράς")
    ax.scatter(sells, d.loc[sells, "Close"], marker="v", s=90, color=DOWN, zorder=5, label="Σήμα πώλησης")
    ax.set_title(f"{ticker} – τελευταίες {len(d)} ημέρες", loc="left", fontsize=13)
    ax.legend(loc="upper left", fontsize=8, frameon=False, ncol=3)
    ax.grid(alpha=0.2)

    ax2.plot(d.index, d["RSI"], color="#762a83", lw=1)
    ax2.axhline(70, color=DOWN, lw=0.8, ls="--")
    ax2.axhline(30, color=UP, lw=0.8, ls="--")
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("RSI", color=MUTED)
    ax2.grid(alpha=0.2)
    for a in (ax, ax2):
        a.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return buf.getvalue()
