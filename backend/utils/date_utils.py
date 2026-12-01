import calendar
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# All "today"/"this month" logic runs in the user's timezone, not the server's
# (and never SQLite's date('now'), which is UTC).
TZ = ZoneInfo(os.environ.get("APP_TZ", "Asia/Jakarta"))

PERIODS = ("today", "this-week", "this-month", "last-month", "all")


def today() -> date:
    return datetime.now(TZ).date()


def today_iso() -> str:
    return today().strftime("%Y-%m-%d")


def days_remaining_in_month(today_iso: str) -> int:
    """Number of days left in the month including today."""
    y, m, d = (int(x) for x in today_iso.split("-"))
    last_day = calendar.monthrange(y, m)[1]
    return last_day - d + 1


def clamp_day_to_month(year: int, month: int, day: int) -> int:
    """Return day clamped to the last day of the given month (e.g. 31 → 28 in Feb)."""
    return min(day, calendar.monthrange(year, month)[1])


def year_month_from_iso(date_iso: str) -> str:
    """Return 'YYYY-MM' from a 'YYYY-MM-DD' string."""
    return date_iso[:7]


def current_year_month() -> str:
    return today().strftime("%Y-%m")


def validate_iso_date(value: str) -> str:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        raise ValueError(f"Date must be in YYYY-MM-DD format, got {value!r}")
    return value


def month_bounds(year: int, month: int) -> tuple[str, str]:
    last = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last:02d}"


def period_range(period: str) -> tuple[str | None, str | None]:
    """Inclusive (start, end) for a named period; (None, None) for 'all'.
    Weeks start on Monday, matching the dashboard's period picker."""
    t = today()
    if period == "today":
        return t.isoformat(), t.isoformat()
    if period == "this-week":
        monday = t - timedelta(days=t.weekday())
        return monday.isoformat(), (monday + timedelta(days=6)).isoformat()
    if period == "this-month":
        return month_bounds(t.year, t.month)
    if period == "last-month":
        y, m = (t.year, t.month - 1) if t.month > 1 else (t.year - 1, 12)
        return month_bounds(y, m)
    if period == "all":
        return None, None
    raise ValueError(f"Unknown period {period!r}. Use one of: {', '.join(PERIODS)}")
