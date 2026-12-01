from backend.db import get_connection
from backend.repositories import recurring_repository as recurring_repo
from backend.services.transaction_service import TYPES, insert_within, require_account, validate_amount
from backend.utils.date_utils import clamp_day_to_month, today


def _materialize(conn, rules, year, month):
    """Mark each rule as run for the month and insert its transaction, on the
    caller's connection so marks and inserts commit (or roll back) together."""
    year_month = f"{year:04d}-{month:02d}"
    results = []
    for rule in rules:
        rule = dict(rule)
        day = clamp_day_to_month(year, month, rule["day_of_month"])
        recurring_repo.mark_run(conn, rule["id"], year_month)
        txn_id, _ = insert_within(
            conn,
            amount=rule["amount"],
            type=rule["type"],
            category=rule["category"],
            subcategory=rule.get("subcategory"),
            note=rule.get("note") or f"recurring: {rule['name']}",
            date=f"{year_month}-{day:02d}",
        )
        results.append({"rule_id": rule["id"], "name": rule["name"], "txn_id": txn_id})
    return results


def materialize_if_needed():
    """
    Insert materialized transactions for any recurring rule that hasn't run
    this month yet. Idempotent: safe to call on every API read.
    """
    t = today()
    with get_connection() as conn:
        due = recurring_repo.get_due(conn, t.strftime("%Y-%m"))
        if due:
            _materialize(conn, due, t.year, t.month)


def _validate_fields(conn, fields):
    if "amount" in fields:
        validate_amount(fields["amount"])
    if "type" in fields and fields["type"] not in TYPES:
        raise ValueError(f"Type must be one of {TYPES}, got {fields['type']!r}")
    if "category" in fields:
        require_account(conn, fields["category"])
    if "day_of_month" in fields and not (isinstance(fields["day_of_month"], int) and 1 <= fields["day_of_month"] <= 31):
        raise ValueError("day_of_month must be an integer between 1 and 31")
    if "name" in fields and not str(fields["name"]).strip():
        raise ValueError("name must not be empty")


def list_rules():
    return recurring_repo.get_all()


def get_rule(rule_id: int):
    return recurring_repo.get_by_id(rule_id)


def create_rule(name, amount, type, category, day_of_month,
                subcategory=None, note=None, enabled=1):
    with get_connection() as conn:
        _validate_fields(conn, {"name": name, "amount": amount, "type": type,
                                "category": category, "day_of_month": day_of_month})
    rule_id = recurring_repo.create(
        name=name, amount=amount, type=type, category=category,
        day_of_month=day_of_month, subcategory=subcategory,
        note=note, enabled=enabled,
    )
    return recurring_repo.get_by_id(rule_id)


def update_rule(rule_id: int, **fields) -> dict | None:
    with get_connection() as conn:
        _validate_fields(conn, fields)
    ok = recurring_repo.update(rule_id, **fields)
    return recurring_repo.get_by_id(rule_id) if ok else None


def delete_rule(rule_id: int) -> bool:
    return recurring_repo.delete(rule_id)


def run_now():
    """Force materialization for current month regardless of last_run_month."""
    t = today()
    with get_connection() as conn:
        rules = conn.execute(
            "SELECT * FROM recurring_transactions WHERE enabled = 1 ORDER BY id ASC"
        ).fetchall()
        return _materialize(conn, rules, t.year, t.month)
