"""Προτιμήσεις χρήστη που χρησιμοποιούνται σε πολλές σελίδες."""
import db
import fees as Fe


def broker_for_user(uid: int):
    key = db.get_setting(uid, "broker", "")
    if key == "custom":
        g = lambda k, d: float(db.get_setting(uid, k, d) or d)
        return Fe.custom_broker(g("fee_pct", 0.0) / 100, g("fee_min", 0.0), g("fee_fixed", 0.0), g("fee_fx", 0.0) / 100)
    return Fe.BY_KEY.get(key)


def cost_line(uid: int, ticker: str, amount: float, price: float = 0.0) -> str:
    """Μία γραμμή: κόστος αγοράς+πώλησης στη χρηματιστηριακή του χρήστη και η φθηνότερη εναλλακτική."""
    m = Fe.market_of(ticker)
    mine = broker_for_user(uid)
    rows = [r for r in Fe.compare(m, amount, price=price) if r["available"]]
    best = rows[0] if rows else None
    parts = []
    if mine:
        rt = Fe.round_trip(mine, m, amount, price)
        parts.append(f"με τη **{mine.name}**: {rt['total']:,.2f}€ ({rt['pct']:.2%})" if rt
                     else f"η **{mine.name}** δεν προσφέρει αυτή την αγορά")
    if best and (not mine or best["key"] != mine.key):
        parts.append(f"φθηνότερη γνωστή: **{best['name']}** {best['round_trip']:,.2f}€ ({best['round_trip_pct']:.2%})")
    return f"Κόστος αγοράς + πώλησης {amount:,.0f}€: " + " · ".join(parts) if parts else ""
