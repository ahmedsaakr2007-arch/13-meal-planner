"""Cross-check the numbers a visitor sees against the database itself.

Every figure below is produced twice: once by the app's own logic, and once by
plain SQL and arithmetic written here from the schema. If the two disagree the
demo is telling a buyer something its own data does not support.

    python3 tools/numbers_check.py

Runs against a fresh visitor copy of the shipped template, rebased onto today the
same way api/index.py does it, so it checks the demo as it will be served.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.retime import rebase  # noqa: E402
from logic.hub import PlateWiseHub  # noqa: E402

TOL = 0.06
fails: list[str] = []


def check(name: str, shown, computed, tol: float = TOL) -> None:
    ok = abs(float(shown) - float(computed)) <= tol
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: app {shown} vs data {round(float(computed), 2)}")
    if not ok:
        fails.append(name)


def sql_cost_per_serving(con, rid: int) -> float:
    row = con.execute(
        "SELECT SUM(ri.qty * (SELECT MIN(price) FROM store_prices WHERE ingredient_id = i.id)), r.servings "
        "FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id JOIN recipes r ON r.id = ri.recipe_id "
        "WHERE ri.recipe_id = ?", (rid,)).fetchone()
    total, servings = row
    return round(float(total or 0) / max(1, int(servings or 1)), 2)


def sql_kcal_per_serving(con, rid: int) -> float:
    row = con.execute(
        "SELECT SUM(ri.qty * i.kcal), r.servings FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id "
        "JOIN recipes r ON r.id = ri.recipe_id WHERE ri.recipe_id = ?", (rid,)).fetchone()
    total, servings = row
    return float(total or 0) / max(1, int(servings or 1))


def main() -> int:
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "check.db")
    shutil.copyfile("data/demo-template.db", path)
    moved = rebase(path)
    print(f"rebase: {moved}")
    con = Database(path)
    con.connect()
    hub = PlateWiseHub(con)
    today = date.today()
    week = (today - timedelta(days=today.weekday())).isoformat()
    raw = __import__("sqlite3").connect(path)

    print(f"\nweek {week}")
    uids = [1] + [r[0] for r in raw.execute("SELECT id FROM users WHERE household_id IN (2, 3) ORDER BY id LIMIT 2")]
    for uid in uids:
        p = hub.plan(uid, week)
        hid = p["plan"]["household_id"]
        print(f"\nuser {uid} (household {hid}): {p['meal_count']} meals, cost {p['cost']}, budget {p['budget']}, state {p['budget_state']}")
        meals = raw.execute("SELECT day, slot, recipe_id, servings, cooked, leftover_of FROM plan_meals WHERE plan_id = ?", (p["plan"]["id"],)).fetchall()
        total = 0.0
        day_cost = [0.0] * 7
        day_kcal = [0.0] * 7
        for day_i, slot, rid, servings, cooked, leftover in meals:
            c = 0.0 if leftover else sql_cost_per_serving(raw, rid) * servings
            total += c
            day_cost[day_i] += c
            day_kcal[day_i] += sql_kcal_per_serving(raw, rid)
        check(f"household {hid} plan cost", p["cost"], total, 0.02)
        check(f"household {hid} meal count", p["meal_count"], len(meals), 0)
        check(f"household {hid} cooked count", p["cooked"], sum(1 for m in meals if m[4]), 0)
        check(f"household {hid} budget state", 1 if p["budget_state"] == ("over" if p["cost"] >= p["budget"] else "warning" if p["cost"] >= 0.9 * p["budget"] else "ok") else 0, 1, 0)
        worst_cost = max(abs(p["days"][d]["cost"] - day_cost[d]) for d in range(7))
        worst_kcal = max(abs(p["days"][d]["kcal"] - day_kcal[d]) for d in range(7))
        print(f"  worst day cost gap {round(worst_cost, 3)}, worst day kcal gap {round(worst_kcal, 2)}")
        if worst_cost > 0.2 or worst_kcal > 1.0:
            fails.append(f"household {hid} day totals")

        g = hub.grocery(uid)
        if g["list"]:
            sid = g["store_id"] or g["list"]["store_id"] or 0
            rows = raw.execute(
                "SELECT gi.qty, gi.checked, COALESCE((SELECT price FROM store_prices WHERE store_id = ? AND ingredient_id = gi.ingredient_id), i.price) "
                "FROM grocery_items gi JOIN ingredients i ON i.id = gi.ingredient_id WHERE gi.list_id = ?", (sid, g["list"]["id"])).fetchall()
            total_g = sum(qty * price for qty, checked, price in rows if (not checked) or qty)
            check(f"household {hid} grocery total", g["total"], total_g, 0.02)
            check(f"household {hid} grocery count", g["count"], len(rows), 0)

    # The recipe page shows cost and calories PER SERVING and scales only the ingredient
    # quantities, so that is what these compare against; the scaled quantities are checked
    # separately, because a page that scales one and not the other is the fault worth catching.
    rid, base_servings = raw.execute("SELECT id, servings FROM recipes WHERE status = 'published' ORDER BY id LIMIT 1").fetchone()
    r = hub.recipe(1, rid, 6)
    check("recipe cost per serving", r["cost"], sql_cost_per_serving(raw, rid), 0.03)
    check("recipe kcal per serving", r["nutrition"]["kcal"], round(sql_kcal_per_serving(raw, rid), 1), 0.6)
    want = 6
    worst = 0.0
    for line in r["ingredients"]:
        expected = round(line["qty"] * want / max(1, base_servings), 2)
        worst = max(worst, abs(line["qty_scaled"] - expected))
    print(f"  {'ok  ' if worst <= 0.02 else 'FAIL'} scaled quantities at {want} servings: worst gap {round(worst, 3)}")
    if worst > 0.02:
        fails.append("scaled quantities")

    published = raw.execute("SELECT COUNT(*) FROM recipes WHERE status = 'published'").fetchone()[0]
    listed = hub.recipes(1)
    check("published recipes on the list", len(listed), published, 0)

    print("\n" + ("NUMBERS AGREE" if not fails else "MISMATCHES: " + ", ".join(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
