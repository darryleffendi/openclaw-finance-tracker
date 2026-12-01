from backend.db import get_connection

AUTO_DIST_NOTE = "auto-distribution"
# Auto-distribution rows written by month-end settlement carry this subcategory.
SETTLEMENT_SUBCATEGORY = "settlement"


# ── Operations that take a caller-supplied connection ──────────────────────
# Used by services that compose multiple writes into one transaction.

def insert(conn, *, amount, type, category, subcategory, note, date, parent_id=None):
    cursor = conn.execute(
        "INSERT INTO transactions (date, amount, type, category, subcategory, note, parent_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (date, amount, type, category, subcategory, note, parent_id),
    )
    return cursor.lastrowid


def delete(conn, txn_id):
    conn.execute("DELETE FROM transactions WHERE id = ?", (txn_id,))


def get_by_id(conn, txn_id):
    return conn.execute(
        "SELECT * FROM transactions WHERE id = ?", (txn_id,)
    ).fetchone()


def update_note(conn, txn_id, note):
    conn.execute("UPDATE transactions SET note = ? WHERE id = ?", (note, txn_id))


def find_children(conn, parent_id):
    return conn.execute(
        "SELECT id, amount, type, category, subcategory, date FROM transactions WHERE parent_id = ?",
        (parent_id,),
    ).fetchall()


def find_settlement_sources(conn, year_month):
    """Parent rows of a month's settlement transfers (deleting them undoes the month)."""
    return conn.execute(
        "SELECT id FROM transactions WHERE subcategory = ? AND parent_id IS NULL AND note = ? "
        "AND strftime('%Y-%m', date) = ?",
        (SETTLEMENT_SUBCATEGORY, AUTO_DIST_NOTE, year_month),
    ).fetchall()


# ── Standalone read operations (own their own connection) ──────────────────

def _range_condition(start, end):
    """SQL condition + named params for an inclusive [start, end] date range.
    Either bound may be None; both None means no condition (all time)."""
    if start and end:
        return "date BETWEEN :start AND :end", {"start": start, "end": end}
    if start:
        return "date >= :start", {"start": start}
    if end:
        return "date <= :end", {"end": end}
    return None, {}


def get_transactions(start=None, end=None, *, category=None, type=None, subcategory=None,
                     search=None, include_internal=True, limit=None):
    """Transactions matching every filter given (all optional, ANDed together),
    newest first. `search` is a case-insensitive substring match on the note.
    include_internal=False drops auto-distribution / transfer rows."""
    condition, params = _range_condition(start, end)
    conditions = [condition] if condition else []
    if category:
        conditions.append("LOWER(category) = LOWER(:category)")
        params["category"] = category
    if type:
        conditions.append("type = :type")
        params["type"] = type
    if subcategory:
        conditions.append("LOWER(subcategory) = LOWER(:subcategory)")
        params["subcategory"] = subcategory
    if search:
        conditions.append("note LIKE :search")
        params["search"] = f"%{search}%"
    if not include_internal:
        conditions.append("note IS NOT :ad")
        params["ad"] = AUTO_DIST_NOTE
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"SELECT * FROM transactions {where} ORDER BY date DESC, id DESC"
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = limit
    with get_connection() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def aggregate_accounts_by_range(start, end):
    """Per-account (category) totals for a date range, shaped like account_buckets
    rows. Auto-distribution transactions are split out into auto_dist_in/out so
    the frontend's spentForAccount() logic works unchanged. `IS`/`IS NOT` is used
    (not =/!=) so NULL-note rows compare correctly."""
    condition, params = _range_condition(start, end)
    where = f"WHERE {condition}" if condition else ""
    params["ad"] = AUTO_DIST_NOTE
    params["st"] = SETTLEMENT_SUBCATEGORY
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                category AS slug,
                COALESCE(SUM(CASE WHEN type='income'  AND note IS NOT :ad THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN type='expense' AND note IS NOT :ad THEN amount ELSE 0 END), 0) AS expense,
                COALESCE(SUM(CASE WHEN type='income'  AND note IS     :ad AND subcategory IS NOT :st THEN amount ELSE 0 END), 0) AS auto_dist_in,
                COALESCE(SUM(CASE WHEN type='expense' AND note IS     :ad AND subcategory IS NOT :st THEN amount ELSE 0 END), 0) AS auto_dist_out,
                COALESCE(SUM(CASE WHEN type='income'  AND note IS     :ad AND subcategory IS     :st THEN amount ELSE 0 END), 0) AS settle_in,
                COALESCE(SUM(CASE WHEN type='expense' AND note IS     :ad AND subcategory IS     :st THEN amount ELSE 0 END), 0) AS settle_out,
                COALESCE(SUM(CASE WHEN type='income' THEN amount ELSE -amount END), 0) AS balance
            FROM transactions
            {where}
            GROUP BY category
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]
