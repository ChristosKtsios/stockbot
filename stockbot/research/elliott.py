"""
Θεωρία κυμάτων Elliott – αντικειμενική υλοποίηση και έλεγχος
============================================================
1) Elliott Wave Oscillator (EWO): SMA5 − SMA35 (ο δείκτης που χρησιμοποιούν οι πλατφόρμες για τα κύματα).
2) Αυτόματη καταμέτρηση κυμάτων με ZigZag (κορυφές/πάτοι που επιβεβαιώνονται ΜΟΝΟ όταν η τιμή
   γυρίσει κατά ένα όριο, άρα χωρίς γνώση του μέλλοντος) και τους 3 απαράβατους κανόνες του Elliott:
     α. το κύμα 2 δεν ξεπερνά την αρχή του κύματος 1
     β. το κύμα 3 δεν είναι το μικρότερο από 1, 3, 5
     γ. το κύμα 4 δεν μπαίνει στην περιοχή του κύματος 1
   Σήματα:  +2 «κύμα 3 σε εξέλιξη» (μετά από έγκυρα 1-2, η τιμή σπάει την κορυφή του 1)
            −2 «ολοκληρώθηκε ανοδικό 5-κυματο» → αναμένεται διόρθωση ABC   (και συμμετρικά για πτώση)
"""
import sys; sys.path.insert(0, '..')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from data_lib import load_all

def ewo(d):
    x = (d.Close.rolling(5).mean() - d.Close.rolling(35).mean()) / d.Close
    z = x / x.rolling(252, min_periods=100).std()
    return pd.Series(np.select([z > 1, z > 0, z < -1, z < 0], [2, 1, -2, -1], 0), index=d.index, dtype=float)

def zigzag_pivots(c, thr):
    """Επιβεβαιωμένα pivots: (ημέρα_επιβεβαίωσης, θέση_pivot, τιμή, τύπος +1 κορυφή / -1 πάτος)."""
    piv, trend, ext_i, ext_p = [], 0, 0, c[0]
    for i in range(1, len(c)):
        p = c[i]
        if trend >= 0:
            if p > ext_p: ext_i, ext_p = i, p
            if trend == 1 and p < ext_p * (1 - thr[i]):
                piv.append((i, ext_i, ext_p, 1)); trend, ext_i, ext_p = -1, i, p
            elif trend == 0 and p < ext_p * (1 - thr[i]):
                piv.append((i, ext_i, ext_p, 1)); trend, ext_i, ext_p = -1, i, p
        if trend <= 0 and not (piv and piv[-1][0] == i):
            if p < ext_p or trend == 0 and p < ext_p: ext_i, ext_p = i, p
            if p > ext_p * (1 + thr[i]):
                piv.append((i, ext_i, ext_p, -1)); trend, ext_i, ext_p = 1, i, p
    return piv

def wave_signal(d, k=1.0):
    c = d.Close.to_numpy(float)
    vol = d.Close.pct_change().rolling(60, min_periods=20).std().bfill().to_numpy()
    thr = np.clip(k * vol * np.sqrt(20), 0.04, 0.35)          # όριο αναστροφής ≈ κίνηση ενός μήνα
    piv = zigzag_pivots(c, thr)
    sig = np.zeros(len(c)); conf = [p[0] for p in piv]
    j = 0; hold, hold_until = 0, -1
    for i in range(len(c)):
        while j < len(piv) and piv[j][0] <= i: j += 1
        P = piv[:j]
        s = 0
        if len(P) >= 6:
            v = [p[2] for p in P[-6:]]; t = [p[3] for p in P[-6:]]
            w1, w3, w5 = abs(v[1] - v[0]), abs(v[3] - v[2]), abs(v[5] - v[4])
            if t == [-1, 1, -1, 1, -1, 1] and v[2] > v[0] and v[4] > v[1] and v[3] > v[1] and v[5] > v[3] and w3 >= min(w1, w5):
                hold, hold_until = -2, P[-1][0] + 40                # τέλος ανοδικού 5-κυματος → διόρθωση
            if t == [1, -1, 1, -1, 1, -1] and v[2] < v[0] and v[4] < v[1] and v[3] < v[1] and v[5] < v[3] and w3 >= min(w1, w5):
                hold, hold_until = 2, P[-1][0] + 40
        if len(P) >= 3 and s == 0:
            v = [p[2] for p in P[-3:]]; t = [p[3] for p in P[-3:]]
            if t == [-1, 1, -1] and v[2] > v[0] and c[i] > v[1]: s = 2       # κύμα 3 ανοδικό σε εξέλιξη
            if t == [1, -1, 1] and v[2] < v[0] and c[i] < v[1]: s = -2       # κύμα 3 καθοδικό
        if i <= hold_until and s == 0: s = hold
        sig[i] = s
    return pd.Series(sig, index=d.index)

if __name__ == "__main__":
    D = load_all(); SPLIT = pd.Timestamp("2014-01-01"); rows = []
    for name, d in D.items():
        c = d.Close
        X = pd.DataFrame({"ewo": ewo(d), "wave": wave_signal(d), "wave_k15": wave_signal(d, 1.5),
                          "fwd20": c.shift(-20) / c - 1, "ret1": c.pct_change().shift(-1),
                          "fvol": c.pct_change()[::-1].rolling(20).std()[::-1].shift(-1)}).iloc[300:]
        X["series"] = name; rows.append(X)
    P = pd.concat(rows).dropna(subset=["fwd20"])
    # έλεγχος look-ahead: ίδια σήματα σε κομμένα δεδομένα
    d = D["AAPL"]; full = wave_signal(d); cut = wave_signal(d.iloc[:4000])
    print("look-ahead έλεγχος (διαφορές):", int((full.iloc[:4000] != cut).iloc[:3990].sum()))
    for col in ["ewo", "wave", "wave_k15"]:
        print(f"\n== {col} ==  (κάλυψη: {(P[col] != 0).mean():.0%} των ημερών)")
        for per in ["train", "test"]:
            Q = P[(P.index < SPLIT) if per == "train" else (P.index >= SPLIT)]
            ics = [g[col].corr(g.fwd20, method="spearman") for _, g in Q.groupby("series") if g[col].std() > 0]
            nz = Q.groupby("series", group_keys=False).apply(lambda g: g.iloc[::20])
            pos, neg = nz.loc[nz[col] > 0, "fwd20"], nz.loc[nz[col] < 0, "fwd20"]
            t = (pos.mean() - neg.mean()) / np.sqrt(pos.var() / len(pos) + neg.var() / len(neg))
            vr = Q.loc[Q[col] < 0, "fvol"].mean() / Q.loc[Q[col] > 0, "fvol"].mean()
            # στρατηγική long όταν σήμα > 0
            sh = []
            for _, g in Q.groupby("series"):
                r = (g.ret1.fillna(0) * (g[col] > 0) - (g[col] > 0).astype(float).diff().abs().fillna(0) * 0.001)
                h = g.ret1.fillna(0)
                if r.std() > 0: sh.append((np.sqrt(252) * r.mean() / r.std(), np.sqrt(252) * h.mean() / h.std()))
            sh = np.array(sh)
            print(f"  {per:<5} IC {np.nanmean(ics):+.3f} · διαφορά 20ημ θετικό−αρνητικό {pos.mean() - neg.mean():+.2%} (t={t:+.2f}) · "
                  f"vol(−)/vol(+) {vr:.2f} · Sharpe {sh[:, 0].mean():.2f} vs κράτηση {sh[:, 1].mean():.2f}")
    # ειδικά: μετά από «ολοκληρωμένο 5-κυματο» έρχεται πράγματι διόρθωση;
    for per in ["train", "test"]:
        Q = P[(P.index < SPLIT) if per == "train" else (P.index >= SPLIT)]
        print(f"\n{per}: μέση απόδοση 20ημ: γενικά {Q.fwd20.mean():+.2%} · σε 'κύμα 3' {Q.loc[Q.wave == 2, 'fwd20'].mean():+.2%} · "
              f"μετά από ανοδικό 5-κυματο {Q.loc[Q.wave == -2, 'fwd20'].mean():+.2%}")
