---
name: personal-finance-transaction-management
description: Manage individual finance transactions one at a time. Use this skill when the user wants to record a single income or expense, query transactions, get summaries, manage account balances/budgets, manage recurring rules, check today's allowance, or when a new query type is needed that the CLI doesn't yet support.
---

# Personal Finance Transaction Management

## Files

- CLI: `~/codespace/personal-finance-tracker/cli.py`
- Backend code: `~/codespace/personal-finance-tracker/backend/` (repositories + services + routes)
- Database: `~/codespace/personal-finance-tracker/finance.db`

All commands run from `~/codespace/personal-finance-tracker` and print compact JSON. On failure they print `{"success": false, "error": "..."}` and exit 1 — relay the error, don't retry blindly.

## Accounts Are the Source of Truth

Valid category slugs and their subcategories live in the DB, not in this file. Run this before inserting when you're not sure of a slug or subcategory:

```bash
python3 cli.py accounts
```

An unknown category is rejected. Don't invent a slug; pick the closest existing account or ask.

Hints for choosing an account (meaning that isn't stored in the DB):
- **salary** — monthly salary only. Auto-distributes to expense/savings accounts in proportion to their budgets.
- **other_income** — any other income (freelance, gifts, refunds). Moved in full to savings.
- **date** — anything spent on or for a date (gifts, dinner).
- **charity** — anything given to people (donations, zakat, helping others).

## Before Writing Anything

- **Dates**: the user is in Asia/Jakarta (WIB). Resolve relative dates ("yesterday", "last Friday") yourself and always pass `--date YYYY-MM-DD` explicitly when it isn't today.
- **Duplicates**: if the user may be repeating an earlier message (same amount + category recently), check first with `query --period this-week --category <slug>` and ask before inserting again.
- **Confirm when unsure**: ask before writing if the category is ambiguous, or the amount looks unusual (e.g. far larger than typical for that account, or possibly missing/extra zeros like 50000 vs 500000).
- Report the inserted `id` back so the user can edit or delete it.

## Inserting a Transaction

```bash
python3 cli.py insert --amount <amount> --type <income|expense> --category "<slug>" [--subcategory "<subcategory>"] [--note "<note>"] [--date YYYY-MM-DD]
```

Examples:

```bash
python3 cli.py insert --amount 50000 --type expense --category food --subcategory gofood --note "lunch"
python3 cli.py insert --amount 10000000 --type income --category salary --note "may salary"
python3 cli.py insert --amount 120000 --type expense --category transport --subcategory flazz --date 2026-05-15
python3 cli.py insert --amount 2000000 --type income --category other_income --subcategory freelance --note "project payment"
```

Amount must be positive; date must be a real `YYYY-MM-DD` date.

## Editing a Transaction (amount and/or note only)

```bash
python3 cli.py edit --id <id> --amount <new_amount>
python3 cli.py edit --id <id> --note "<new_note>"
python3 cli.py edit --id <id> --amount <new_amount> --note "<new_note>"
# Salary / other_income income: editing the amount re-runs the full distribution cascade (row id changes)
# Auto-distribution rows cannot be edited directly — edit the parent salary / other_income row
```

## Querying Transactions

All filters combine. `--start`/`--end` replace `--period` (default `this-month`). Weeks start on Monday.

```bash
# Time window
python3 cli.py query --period today|this-week|this-month|last-month|all
python3 cli.py query --start 2026-10-01 --end 2026-10-31

# Filters (combine freely with the time window)
python3 cli.py query --category food --period last-month
python3 cli.py query --category food --subcategory gofood --start 2026-10-01 --end 2026-10-31
python3 cli.py query --type income --period all
python3 cli.py query --search "alfamart" --period all     # case-insensitive match on note
python3 cli.py query --period all --limit 10              # newest N

# Totals instead of rows
python3 cli.py query --period this-month --summary                 # income / expense / balance / count
python3 cli.py query --category food --period this-month --summary # totals for one account
python3 cli.py query --period this-month --group-by category       # also: subcategory, day, month
python3 cli.py query --period all --type expense --group-by month  # monthly spending trend
```

Auto-distribution and transfer rows are hidden from row listings by default (add `--include-internal` to see them) and always excluded from `--summary` / `--group-by`.

## Today's Allowance

```bash
python3 cli.py today
# Total daily allowance + per-category breakdown for accounts with daily_budget_enabled=1
# Formula per account: this month's balance (funded via salary distribution - spent) / days remaining incl. today
```

Allowance depends on this month's salary having been recorded. If it looks negative early in the month, check whether this month's salary exists before telling the user they're over budget.

## Updating an Account

```bash
python3 cli.py set-account --slug food --monthly-budget 2500000
python3 cli.py set-account --slug food --daily-budget-enabled 1
python3 cli.py set-account --slug food --subcategories "dine,gofood,grabfood,snack"
python3 cli.py set-account --slug food --monthly-budget 2500000 --daily-budget-enabled 1 --subcategories "dine,gofood"
# Accepts any subset of the above flags; updates only what is provided
```

## Deleting a Transaction

```bash
python3 cli.py delete --id <id>
# If the deleted transaction is a salary / other_income income, its auto-distribution rows are also deleted
```

## Recurring Transaction Rules

```bash
# List all rules
python3 cli.py recurring list

# Create a rule (fires on day N of each month)
python3 cli.py recurring add --name "Rent" --amount 2200000 --type expense --category fixed --day-of-month 25 --note "monthly rent"
python3 cli.py recurring add --name "Salary" --amount 19875000 --type income --category salary --day-of-month 1 --note "monthly salary"

# Update a rule
python3 cli.py recurring update --id <id> --amount 2400000
python3 cli.py recurring update --id <id> --enabled 0  # disable
python3 cli.py recurring update --id <id> --enabled 1  # re-enable

# Delete a rule
python3 cli.py recurring delete --id <id>
```

Rules materialize automatically on the first dashboard (API) load of each month. CLI commands do not trigger this.
Salary recurring rules trigger the full auto-distribution cascade.
Day-of-month is clamped to the last day of the month (e.g. day 31 in February → day 28).

`python3 cli.py recurring run` is **not idempotent**: it inserts every enabled rule for the current month again, even if they already ran (a second salary means a second distribution). Only run it when the user explicitly asks, after checking with `query --period this-month` that the rules' transactions are missing.

## Transferring Between Accounts

```bash
python3 cli.py transfer --from food --to entertainment --amount 200000
python3 cli.py transfer --from food --to savings --amount 500000 --date 2026-05-20
```

Writes an expense on the source and an income on the target (both auto-distribution rows), so balances move but income/expense totals don't. Transfers can't be edited; delete the source row (returned `id`) to undo — the target row is removed with it.

## Month-End Settlement

```bash
python3 cli.py settle --month 2026-09          # settle a finished month
python3 cli.py settle --month 2026-10 --force  # settle the current month anyway
python3 cli.py settle --month 2026-09 --undo   # remove that month's settlement
```

Brings every expense account's balance for the month to 0 with transfers dated the month's last day (subcategory `settlement`). Leftovers go to savings; deficits are covered from savings, then investments (which may go negative). Re-running only settles what changed since (e.g. late transactions).

## Extending with New Query Types

First try to answer with the existing `query` filters, `--summary` and `--group-by` — they cover most questions ("top accounts this month", "gofood spend in October", "monthly trend"). Only if they truly can't:

1. Add a new function to the appropriate `backend/` module (`repositories/transaction_repository.py`, `repositories/account_repository.py`, or `services/summary_service.py`) following the existing patterns
2. Add a new `--flag` to the `query` subparser in `cli.py`
3. Handle the new flag in the `elif args.command == "query":` block
4. Test the new command before responding to the user

Always confirm with the user before writing to files.

## Response Format

Parse the JSON output and present it in a readable format. For summaries, show income, expense and balance. For lists, group by date or account as appropriate. Use IDR (Rp) for currency.
