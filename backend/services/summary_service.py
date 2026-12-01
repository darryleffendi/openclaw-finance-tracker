from backend.repositories.transaction_repository import get_transactions
from backend.utils.date_utils import period_range


def get_summary(period: str = "this-month"):
    start, end = period_range(period)
    return {**get_summary_range(start, end), "period": period}


def get_summary_range(start, end, **filters):
    """Income/expense/net for an inclusive [start, end] date range (either bound
    optional), aggregated from the transactions table, optionally narrowed by
    get_transactions filters. Auto-distribution and transfer rows are excluded:
    they move money between accounts, not in or out."""
    real_txns = get_transactions(start, end, include_internal=False, **filters)
    income = sum(t["amount"] for t in real_txns if t["type"] == "income")
    expense = sum(t["amount"] for t in real_txns if t["type"] == "expense")
    return {
        "period": "custom",
        "start": start,
        "end": end,
        "income": income,
        "expense": expense,
        "balance": income - expense,
        "transaction_count": len(real_txns),
    }


GROUP_KEYS = {
    "category": lambda t: t["category"],
    "subcategory": lambda t: t["subcategory"] or "(none)",
    "day": lambda t: t["date"],
    "month": lambda t: t["date"][:7],
}


def get_group_totals(start, end, group_by, **filters):
    """Income/expense/count per group (category, subcategory, day or month) for
    transactions matching the filters, internal rows excluded. Sorted by expense
    descending, except day/month which are chronological."""
    key = GROUP_KEYS[group_by]
    groups = {}
    for t in get_transactions(start, end, include_internal=False, **filters):
        g = groups.setdefault(key(t), {group_by: key(t), "income": 0, "expense": 0, "count": 0})
        g[t["type"]] += t["amount"]
        g["count"] += 1
    rows = list(groups.values())
    if group_by in ("day", "month"):
        return sorted(rows, key=lambda g: g[group_by])
    return sorted(rows, key=lambda g: g["expense"], reverse=True)
