#!/usr/bin/env python3
import argparse
import json
import sys
from backend.repositories.account_repository import get_account, get_accounts, update_account, update_account_budget
from backend.repositories.transaction_repository import get_transactions
from backend.services.today_service import get_today
from backend.services.settlement_service import settle, unsettle
from backend.services.recurring_service import (
    create_rule,
    delete_rule,
    get_rule,
    list_rules,
    run_now,
    update_rule,
)
from backend.services.summary_service import GROUP_KEYS, get_group_totals, get_summary_range
from backend.services.transaction_service import delete_transaction, insert_transaction, transfer, update_transaction
from backend.utils.date_utils import PERIODS, period_range


def emit(obj):
    """Compact JSON on stdout — the AI reads this, so skip indentation."""
    print(json.dumps(obj, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Finance Tracker CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Insert
    insert_parser = subparsers.add_parser("insert", help="Insert a transaction")
    insert_parser.add_argument("--amount", type=float, required=True)
    insert_parser.add_argument("--type", choices=["income", "expense"], required=True)
    insert_parser.add_argument("--category", required=True)
    insert_parser.add_argument("--subcategory", default=None)
    insert_parser.add_argument("--note", default=None)
    insert_parser.add_argument("--date", default=None, help="YYYY-MM-DD, defaults to today")

    # Query
    # All filters combine; --start/--end replace --period.
    query_parser = subparsers.add_parser("query", help="Query transactions")
    query_parser.add_argument("--period", choices=PERIODS, default="this-month")
    query_parser.add_argument("--start", default=None, help="Range start YYYY-MM-DD (overrides --period)")
    query_parser.add_argument("--end", default=None, help="Range end YYYY-MM-DD (overrides --period)")
    query_parser.add_argument("--category", default=None, help="Filter by account slug")
    query_parser.add_argument("--subcategory", default=None)
    query_parser.add_argument("--type", choices=["income", "expense"], default=None)
    query_parser.add_argument("--search", default=None, help="Case-insensitive substring match on note")
    query_parser.add_argument("--limit", type=int, default=None, help="Return at most N rows (newest first)")
    query_parser.add_argument("--include-internal", action="store_true",
                              help="Include auto-distribution / transfer rows (hidden by default)")
    query_mode = query_parser.add_mutually_exclusive_group()
    query_mode.add_argument("--summary", action="store_true", help="Return income/expense totals only")
    query_mode.add_argument("--group-by", choices=list(GROUP_KEYS), default=None,
                            help="Return totals per category, subcategory, day or month")

    # Delete
    delete_parser = subparsers.add_parser("delete", help="Delete a transaction by ID")
    delete_parser.add_argument("--id", type=int, required=True)

    # Edit (amount and/or note only; type/category are immutable)
    edit_parser = subparsers.add_parser("edit", help="Edit a transaction's amount and/or note")
    edit_parser.add_argument("--id", type=int, required=True, help="Transaction id")
    edit_parser.add_argument("--amount", type=float, default=None, help="New amount in IDR")
    edit_parser.add_argument("--note", default=None, help="New note")

    # Transfer
    transfer_parser = subparsers.add_parser("transfer", help="Move money from one account to another")
    transfer_parser.add_argument("--from", dest="source_account", required=True, help="Source account slug")
    transfer_parser.add_argument("--to", dest="target_account", required=True, help="Target account slug")
    transfer_parser.add_argument("--amount", type=float, required=True)
    transfer_parser.add_argument("--date", default=None, help="YYYY-MM-DD, defaults to today")

    # Settle
    settle_parser = subparsers.add_parser("settle", help="Settle a month: zero expense balances via savings/investments")
    settle_parser.add_argument("--month", required=True, help="YYYY-MM")
    settle_parser.add_argument("--force", action="store_true", help="Allow settling the current (unfinished) month")
    settle_parser.add_argument("--undo", action="store_true", help="Remove the month's settlement transfers")

    # Accounts
    subparsers.add_parser("accounts", help="List all accounts with balances")

    # Categories (legacy alias for accounts)
    subparsers.add_parser("categories", help="[deprecated] Use 'accounts' instead")

    # Set budget (legacy — kept for back-compat; prefer set-account)
    set_budget_parser = subparsers.add_parser("set-budget", help="[deprecated] Update monthly budget; prefer 'set-account'")
    set_budget_parser.add_argument("--account", required=True, help="Account slug")
    set_budget_parser.add_argument("--amount", type=float, required=True, help="New monthly budget in IDR")

    # Set account (any subset of fields)
    set_account_parser = subparsers.add_parser("set-account", help="Update any account fields (partial)")
    set_account_parser.add_argument("--slug", required=True, help="Account slug")
    set_account_parser.add_argument("--monthly-budget", type=float, default=None, help="New monthly budget in IDR")
    set_account_parser.add_argument("--daily-budget-enabled", type=int, choices=[0, 1], default=None,
                                    help="Whether this account contributes to today's allowance (0 or 1)")
    set_account_parser.add_argument("--subcategories", default=None,
                                    help="Comma-separated subcategory list, e.g. 'dine,gofood,snack' (use empty string to clear)")
    set_account_parser.add_argument("--display-name", default=None, help="Display name")

    # Today's allowance
    subparsers.add_parser("today", help="Show today's daily spending allowance")

    # Recurring rules
    recurring_parser = subparsers.add_parser("recurring", help="Manage recurring transaction rules")
    recurring_sub = recurring_parser.add_subparsers(dest="recurring_action", required=True)

    recurring_sub.add_parser("list", help="List all recurring rules")

    rec_add = recurring_sub.add_parser("add", help="Create a recurring rule")
    rec_add.add_argument("--name", required=True, help="Display name for the rule")
    rec_add.add_argument("--amount", type=float, required=True)
    rec_add.add_argument("--type", choices=["income", "expense"], required=True)
    rec_add.add_argument("--category", required=True)
    rec_add.add_argument("--day-of-month", type=int, required=True, help="Day 1-31 (clamped to month-end if needed)")
    rec_add.add_argument("--subcategory", default=None)
    rec_add.add_argument("--note", default=None)
    rec_add.add_argument("--disabled", action="store_true", help="Create in disabled state")

    rec_update = recurring_sub.add_parser("update", help="Update a recurring rule")
    rec_update.add_argument("--id", type=int, required=True, help="Rule id")
    rec_update.add_argument("--name", default=None)
    rec_update.add_argument("--amount", type=float, default=None)
    rec_update.add_argument("--day-of-month", type=int, default=None)
    rec_update.add_argument("--enabled", type=int, choices=[0, 1], default=None, help="Enable (1) or disable (0)")
    rec_update.add_argument("--note", default=None)

    rec_delete = recurring_sub.add_parser("delete", help="Delete a recurring rule")
    rec_delete.add_argument("--id", type=int, required=True, help="Rule id")

    recurring_sub.add_parser("run", help="Force-materialize all enabled rules for the current month")

    args = parser.parse_args()

    if args.command == "insert":
        try:
            txn_id, distributed = insert_transaction(
                amount=args.amount,
                type=args.type,
                category=args.category,
                subcategory=args.subcategory,
                note=args.note,
                date=args.date,
            )
        except ValueError as e:
            emit({"success": False, "error": str(e)})
            sys.exit(1)
        result = {"success": True, "id": txn_id}
        if distributed:
            result["distributions"] = distributed
        emit(result)

    elif args.command == "query":
        start, end = (args.start, args.end) if (args.start or args.end) else period_range(args.period)
        filters = {"category": args.category, "subcategory": args.subcategory,
                   "type": args.type, "search": args.search}
        if args.summary:
            result = get_summary_range(start, end, **filters)
            if not (args.start or args.end):
                result["period"] = args.period
        elif args.group_by:
            result = get_group_totals(start, end, args.group_by, **filters)
        else:
            result = get_transactions(start, end, include_internal=args.include_internal,
                                      limit=args.limit, **filters)
        emit(result)

    elif args.command == "delete":
        success = delete_transaction(args.id)
        emit({"success": success, "id": args.id})

    elif args.command == "edit":
        if args.amount is None and args.note is None:
            emit({"success": False, "error": "Supply --amount and/or --note"})
            sys.exit(1)
        try:
            result = update_transaction(args.id, amount=args.amount, note=args.note)
        except ValueError as e:
            emit({"success": False, "error": str(e)})
            sys.exit(1)
        if result is None:
            emit({"success": False, "error": "Transaction not found"})
            sys.exit(1)
        emit({"success": True, **result})

    elif args.command == "transfer":
        try:
            result = transfer(args.source_account, args.target_account, args.amount, args.date)
        except ValueError as e:
            emit({"success": False, "error": str(e)})
            sys.exit(1)
        emit({"success": True, **result})

    elif args.command == "settle":
        try:
            result = unsettle(args.month) if args.undo else settle(args.month, force=args.force)
        except ValueError as e:
            emit({"success": False, "error": str(e)})
            sys.exit(1)
        emit({"success": True, **result})

    elif args.command in ("accounts", "categories"):
        if args.command == "categories":
            print("Note: 'categories' is deprecated, use 'accounts' instead", file=sys.stderr)
        emit(get_accounts())

    elif args.command == "set-budget":
        success = update_account_budget(args.account, args.amount)
        emit({"success": success, "account": args.account, "monthly_budget": args.amount})

    elif args.command == "set-account":
        fields = {}
        if args.monthly_budget is not None:
            fields["monthly_budget"] = args.monthly_budget
        if args.daily_budget_enabled is not None:
            fields["daily_budget_enabled"] = args.daily_budget_enabled
        if args.subcategories is not None:
            fields["subcategories"] = [s.strip() for s in args.subcategories.split(",") if s.strip()]
        if args.display_name is not None:
            fields["display_name"] = args.display_name
        if not fields:
            emit({"success": False, "error": "Supply at least one of --monthly-budget, --daily-budget-enabled, --subcategories, --display-name"})
            sys.exit(1)
        try:
            ok = update_account(args.slug, **fields)
        except ValueError as e:
            emit({"success": False, "error": str(e)})
            sys.exit(1)
        if not ok:
            emit({"success": False, "error": "Account not found"})
            sys.exit(1)
        emit({"success": True, "account": get_account(args.slug)})

    elif args.command == "today":
        emit(get_today())

    elif args.command == "recurring":
        if args.recurring_action == "list":
            emit(list_rules())

        elif args.recurring_action == "add":
            try:
                rule = create_rule(
                    name=args.name,
                    amount=args.amount,
                    type=args.type,
                    category=args.category,
                    day_of_month=args.day_of_month,
                    subcategory=args.subcategory,
                    note=args.note,
                    enabled=0 if args.disabled else 1,
                )
            except ValueError as e:
                emit({"success": False, "error": str(e)})
                sys.exit(1)
            emit(rule)

        elif args.recurring_action == "update":
            fields = {}
            if args.name is not None:
                fields["name"] = args.name
            if args.amount is not None:
                fields["amount"] = args.amount
            if args.day_of_month is not None:
                fields["day_of_month"] = args.day_of_month
            if args.enabled is not None:
                fields["enabled"] = args.enabled
            if args.note is not None:
                fields["note"] = args.note
            if not fields:
                emit({"success": False, "error": "No fields to update"})
                sys.exit(1)
            try:
                result = update_rule(args.id, **fields)
            except ValueError as e:
                emit({"success": False, "error": str(e)})
                sys.exit(1)
            if result is None:
                emit({"success": False, "error": "Rule not found"})
                sys.exit(1)
            emit(result)

        elif args.recurring_action == "delete":
            if get_rule(args.id) is None:
                emit({"success": False, "error": "Rule not found"})
                sys.exit(1)
            delete_rule(args.id)
            emit({"success": True, "id": args.id})

        elif args.recurring_action == "run":
            results = run_now()
            emit({"materialized": len(results), "transactions": results})


if __name__ == "__main__":
    main()
