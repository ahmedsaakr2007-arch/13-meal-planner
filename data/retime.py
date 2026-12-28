"""Move the shipped demo onto today.

`data/demo-template.db` is committed with the dates it was seeded on, and every
visitor's database is copied from it verbatim, so a demo opened three weeks later
shows three weeks ago: the newest week plan belongs to a week that has passed,
the food and water logs stop on the seed day, and the current week comes up empty
because the app creates it correctly and nothing was ever seeded into it.

`rebase()` runs once, on the visitor's fresh copy, and moves the seeded dates
forward. Week-shaped columns move by whole weeks so a week plan stays on a Monday
and the seven-day grid still lines up; day-shaped columns move by whole days so
the newest log lands on today. Nothing is deleted and no row is invented: the
same template reads as today whenever it is opened.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

# Columns that sit on the week grid: they move in multiples of seven days.
WEEK_COLUMNS = (
    ("plans", "week_start"),
    ("users", "created"),
    ("recipes", "created"),
    ("ratings", "created"),
)

# Columns that describe a day: they move in whole days, anchored on the newest log.
DAY_COLUMNS = (
    ("nutrition_log", "day"),
    ("water_log", "day"),
    ("pantry_items", "bought"),
    ("pantry_items", "expires"),
    # Timestamps that sit beside a moved date. Without these a shopping list is
    # named for a week it was created a fortnight before, and a favourite reads
    # as added months before the recipe it was added from existed.
    ("grocery_lists", "created"),
    ("favorites", "added"),
    ("notifications", "created"),
)

_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d")


def _shift(value: object, days: int) -> str | None:
    text = str(value)
    for fmt in _FORMATS:
        try:
            return (datetime.strptime(text, fmt) + timedelta(days=days)).strftime(fmt)
        except ValueError:
            continue
    return None


def _extreme(con: sqlite3.Connection, table: str, column: str, want: str) -> str | None:
    row = con.execute(f"SELECT {want}({column}) FROM {table} WHERE {column} IS NOT NULL AND {column} != ''").fetchone()
    return str(row[0]) if row and row[0] else None


def _move(con: sqlite3.Connection, table: str, column: str, days: int) -> int:
    """Move one column by whole days, newest first, so a unique key on the date
    cannot collide with a row that has not moved yet."""
    order = "DESC" if days > 0 else "ASC"
    rows = con.execute(f"SELECT rowid, {column} FROM {table} WHERE {column} IS NOT NULL AND {column} != '' ORDER BY {column} {order}").fetchall()
    moved = 0
    for rowid, value in rows:
        shifted = _shift(value, days)
        if shifted is not None and shifted != value:
            con.execute(f"UPDATE {table} SET {column} = ? WHERE rowid = ?", (shifted, rowid))
            moved += 1
    return moved


def rebase(path: str, day: date | None = None) -> dict[str, int]:
    """Move a demo database's dates onto `day` (today by default). Returns what moved."""
    today = day or date.today()
    out = {"week_days": 0, "day_days": 0, "rows": 0}
    con = sqlite3.connect(path)
    try:
        newest_plan = _extreme(con, "plans", "week_start", "MAX")
        if newest_plan:
            plan_week = datetime.strptime(newest_plan[:10], "%Y-%m-%d").date()
            this_week = today - timedelta(days=today.weekday())
            out["week_days"] = ((this_week - plan_week).days // 7) * 7
        newest_log = _extreme(con, "nutrition_log", "day", "MAX")
        if newest_log:
            out["day_days"] = (today - datetime.strptime(newest_log[:10], "%Y-%m-%d").date()).days
        for days, columns in ((out["week_days"], WEEK_COLUMNS), (out["day_days"], DAY_COLUMNS)):
            if not days:
                continue
            for table, column in columns:
                out["rows"] += _move(con, table, column, days)
        # A shopping list's name is a date written into a string when the list is
        # made, so moving the week under it leaves the title naming a week that has
        # passed. Rewrite it from the plan it belongs to.
        out["names"] = con.execute(
            "UPDATE grocery_lists SET name = 'Week of ' || (SELECT week_start FROM plans WHERE plans.id = grocery_lists.plan_id) "
            "WHERE plan_id IS NOT NULL AND name LIKE 'Week of %'").rowcount
        con.commit()
    finally:
        con.close()
    return out

