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
        con.commit()
    finally:
        con.close()
    return out


DEMO_HOUSEHOLD = 1


def ensure_demo_week(path: str, day: date | None = None) -> int:
    """Give the demo household the current week's plan if it has none.

    The shipped template seeds plans for the forty sample households and none for
    household 1, the one a visitor lands in, so the app opens on an empty week even
    after the dates are moved. Rather than invent meals, this copies the fullest
    plan the template already holds for the same week into the demo household.
    Returns the number of meal rows copied (0 when there was nothing to do).
    """
    today = day or date.today()
    this_week = (today - timedelta(days=today.weekday())).isoformat()
    con = sqlite3.connect(path)
    try:
        return _fill(con, this_week)
    finally:
        con.close()


def _fill(con: sqlite3.Connection, this_week: str) -> int:
    has = con.execute("SELECT 1 FROM plans WHERE household_id = ? AND week_start = ?", (DEMO_HOUSEHOLD, this_week)).fetchone()
    if has:
        return 0
    source = con.execute(
        "SELECT p.id, p.created_by FROM plans p JOIN plan_meals m ON m.plan_id = p.id "
        "WHERE p.household_id != ? AND p.week_start = ? GROUP BY p.id ORDER BY COUNT(m.id) DESC LIMIT 1",
        (DEMO_HOUSEHOLD, this_week)).fetchone()
    if not source:
        return 0
    src_id, created_by = source
    meals = con.execute("SELECT day, slot, recipe_id, servings, cooked, leftover_of, note FROM plan_meals WHERE plan_id = ?", (src_id,)).fetchall()
    if not meals:
        return 0
    cur = con.execute("INSERT INTO plans (household_id, week_start, status, created_by) VALUES (?, ?, 'draft', ?)",
                      (DEMO_HOUSEHOLD, this_week, created_by))
    new_id = cur.lastrowid
    for day_i, slot, recipe_id, servings, cooked, leftover_of, note in meals:
        con.execute("INSERT INTO plan_meals (plan_id, day, slot, recipe_id, servings, cooked, leftover_of, note) VALUES (?,?,?,?,?,?,?,?)",
                    (new_id, day_i, slot, recipe_id, servings, cooked, leftover_of, note))
    con.commit()
    return len(meals)
