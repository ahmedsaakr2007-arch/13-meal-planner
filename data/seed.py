"""Demo data for PlateWise: 89 published recipes, 95 ingredients, 4 stores, 53 users in 41 households with plans, pantries and three weeks of diary, including the demo household a visitor lands in."""

from __future__ import annotations

import os
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed_catalog import BASE, FAMILIES, ING, STORES, _l  # noqa: E402
from logic import core  # noqa: E402

FIRST = ["Ahmed", "Omar", "Youssef", "Karim", "Mostafa", "Hassan", "Tarek", "Khaled", "Mahmoud", "Ali", "Sara", "Mona", "Nour", "Laila", "Dina", "Salma", "Amira", "Hana", "Yasmin", "Farah", "Emma", "Daniel", "Lucas", "Mia", "Noah", "Olivia", "Priya", "Arjun", "Chen", "Mei"]
LAST = ["Hassan", "Farouk", "Nabil", "Haddad", "Mostafa", "Sabry", "Rizk", "Tawfik", "Reyes", "Brooks", "Nguyen", "Khalil", "Mansour", "Fahmy", "Saleh", "Kim", "Patel", "Schmidt", "Rossi", "Ibrahim"]
COMMENTS = ["Great weeknight dinner.", "Family loved it.", "A bit bland, add more spice.", "Super quick and filling.", "Will cook again.", "Portion was perfect for two.", "Easy to meal prep.", "Kids asked for seconds."]


def seed(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
    db = Database(path)
    db.init_schema()
    rnd = random.Random(1313)
    today = core.today()
    ws = core.week_start(today)

    def ts(days_ago: float = 0, minutes: int = 0) -> str:
        return core.stamp(core.now() - timedelta(days=days_ago, minutes=minutes))

    for k, v in {"app_name": "PlateWise", "default_budget": "120", "currency": "$"}.items():
        db.insert("settings", {"key": k, "value": v})
    # stores and ingredients
    sid = [db.insert("stores", {"name": n, "kind": k, "factor": f, "color": c}) for n, k, f, c in STORES]
    ing: dict[str, int] = {}
    for name, aisle, unit, kcal, p, c, f, fib, price, al, blk, shelf in ING:
        div = 100.0 if unit in ("g", "ml") else 1.0
        pdiv = 1000.0 if unit in ("g", "ml") else 1.0
        ing[name] = db.insert("ingredients", {"name": name, "aisle": aisle, "unit": unit, "kcal": kcal / div, "protein": p / div, "carbs": c / div, "fat": f / div, "fiber": fib / div, "price": round(price / pdiv, 5), "allergen": al, "diet_block": blk, "shelf_days": shelf})
        for s_i, (_, _, factor, _) in zip(sid, STORES):
            db.insert("store_prices", {"store_id": s_i, "ingredient_id": ing[name], "price": round(price / pdiv * factor * rnd.uniform(0.96, 1.05), 5)})
    # users: admin 1, editors 2-3, cooks from 4
    db.insert("households", {"name": "Test Kitchen", "weekly_budget": 150})
    users: list[int] = []
    for name, role in (("Layla Haddad", "admin"), ("Tarek Fahmy", "editor"), ("Priya Patel", "editor")):
        users.append(db.insert("users", {"name": name, "email": name.lower().replace(" ", ".") + "@platewise.test", "role": role, "household_id": 1, "kcal_goal": 2100, "created": ts(300)}))
    diets = ["any"] * 6 + ["vegetarian", "vegetarian", "vegan", "pescatarian", "gluten free", "dairy free", "keto"]
    allergy_pool = ["", "", "", "", "", "nuts", "dairy", "gluten", "shellfish", "egg", "peanut"]
    cooks: list[int] = []
    for h in range(40):
        hid = db.insert("households", {"name": f"{rnd.choice(LAST)} household", "weekly_budget": rnd.choice([80, 100, 120, 150, 180, 220])})
        for c_i in range(1 if h % 4 else 2):
            nm = f"{rnd.choice(FIRST)} {rnd.choice(LAST)}"
            if h == 0 and c_i == 0:
                nm = "Nadia Ismail"
            uid = db.insert("users", {"name": nm, "email": f"{nm.lower().replace(' ', '.')}{h}{c_i}@mail.test", "role": "cook", "household_id": hid, "diet": "any" if h == 0 else rnd.choice(diets), "allergies": "" if h == 0 else rnd.choice(allergy_pool),
                                      "kcal_goal": rnd.choice([1600, 1800, 2000, 2200, 2500]), "protein_goal": rnd.choice([70, 90, 110, 130]), "carbs_goal": 240, "fat_goal": 70, "water_goal": rnd.choice([6, 8, 10]), "created": ts(rnd.randint(5, 280))})
            cooks.append(uid)
        for m_i in range(rnd.choice([0, 1, 1, 2, 3])):
            db.insert("members", {"household_id": hid, "name": rnd.choice(FIRST), "diet": rnd.choice(["any", "any", "any", "vegetarian"]), "allergies": rnd.choice(["", "", "", "nuts", "egg"]), "portion": rnd.choice([0.5, 0.75, 1.0, 1.0, 1.0, 1.5])})
    # The demo household is the one a buyer lands in, so it plans like the rest:
    # without this, household 1 gets no plans and the app opens on an empty week.
    cooks = users + cooks
    demo = users[0]
    # recipes
    editors = users[1:]
    recipe_ids: list[int] = []

    def add_recipe(title: str, cuisine: str, meal: str, serv: int, prep: int, cook: int, diff: str, tags: str, lines: list[tuple[str, float]], steps: list[str]) -> None:
        desc = f"A {diff.lower()} {cuisine.lower()} {meal} for {serv}, ready in {prep + cook} minutes."
        rid = db.insert("recipes", {"title": title, "cuisine": cuisine, "meal": meal, "servings": serv, "prep_min": prep, "cook_min": cook, "difficulty": diff, "author_id": rnd.choice(editors), "status": "published", "description": desc, "created": ts(rnd.randint(20, 250)), "views": rnd.randint(40, 1800)})
        for n, q in lines:
            db.insert("recipe_ingredients", {"recipe_id": rid, "ingredient_id": ing[n], "qty": q})
        for i, t in enumerate(steps, 1):
            db.insert("recipe_steps", {"recipe_id": rid, "pos": i, "text": t, "timer_min": rnd.choice([0, 0, 5, 10, 15, 20]) if i == len(steps) - 1 else 0})
        for t in core.split(tags):
            db.insert("recipe_tags", {"recipe_id": rid, "tag": t})
        recipe_ids.append(rid)

    for title, cu, meal, serv, prep, cook, diff, tags, ings, steps in BASE:
        add_recipe(title, cu, meal, serv, prep, cook, diff, tags, _l(ings), steps)
    for title, cu, meal, serv, prep, cook, diff, tags, prots, qty, ings, steps in FAMILIES:
        for p in prots:
            unit = next(r[2] for r in ING if r[0] == p)
            q = qty if unit == "g" else 150
            tg = tags
            if p in ("Tofu", "Canned black beans", "Canned chickpeas", "Spinach", "Broccoli", "Cauliflower", "Mushrooms", "Sweet potato", "Bell pepper", "Cherry tomatoes", "Blueberries", "Strawberries", "Banana", "Frozen berries", "Avocado", "Cheddar"):
                tg += ",vegetarian"
            pl = p.lower().replace("canned ", "")
            lines: list[tuple[str, float]] = [(p, float(q if unit == "g" else (1 if unit == "pc" else q)))] + _l(ings)
            if unit == "pc":
                lines[0] = (p, 2.0 if p == "Banana" else 1.0)
            add_recipe(title.format(p=pl.capitalize()), cu, meal, serv, prep, cook, diff, tg, lines, [s.format(p_l=pl) for s in steps])
    # drafts and pending from editors
    for t, st in (("Harissa roasted carrots", "pending"), ("Miso mushroom noodles", "pending"), ("Lemon herb couscous", "draft")):
        rid = db.insert("recipes", {"title": t, "cuisine": "Home", "meal": "lunch", "servings": 2, "prep_min": 10, "cook_min": 15, "difficulty": "Easy", "author_id": editors[0], "status": st, "description": "Waiting for review.", "created": ts(2)})
        for n, q in (("Carrot", 4), ("Olive oil", 2), ("Couscous", 120)):
            db.insert("recipe_ingredients", {"recipe_id": rid, "ingredient_id": ing[n], "qty": q})
        for i, tx in enumerate(["Prepare the ingredients.", "Cook until tender."], 1):
            db.insert("recipe_steps", {"recipe_id": rid, "pos": i, "text": tx, "timer_min": 0})
    # plans, cooked meals, diary, pantry
    dinners = [r for r in db.rows("SELECT id, meal, servings FROM recipes WHERE status = 'published'")]
    by_meal = {m: [r for r in dinners if r["meal"] == m] for m in core.SLOTS}
    for uid in cooks:
        hid = db.value("SELECT household_id FROM users WHERE id = ?", [uid])
        for wk in (-2, -1, 0):
            start = ws + timedelta(weeks=wk)
            if db.value("SELECT 1 FROM plans WHERE household_id = ? AND week_start = ?", [hid, start.isoformat()], 0):
                continue
            pid = db.insert("plans", {"household_id": hid, "week_start": start.isoformat(), "status": "locked" if wk < 0 else "draft", "created_by": uid})
            used: set[int] = set()
            for day in range(7):
                for slot in ("breakfast", "lunch", "dinner"):
                    if rnd.random() < (0.9 if uid == demo else 0.55):
                        r = rnd.choice([x for x in by_meal[slot] if x["id"] not in used] or by_meal[slot])
                        used.add(r["id"])
                        d = start + timedelta(days=day)
                        cooked = 1 if d < today or (d == today and slot == "breakfast") else 0
                        pm = db.insert("plan_meals", {"plan_id": pid, "day": day, "slot": slot, "recipe_id": r["id"], "servings": 2.0 + rnd.choice([0, 1, 2]), "cooked": cooked})
                        if cooked:
                            n = core.nutrition(db.rows("SELECT ri.qty, i.kcal, i.protein, i.carbs, i.fat, i.fiber FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id WHERE ri.recipe_id = ?", [r["id"]]), r["servings"])
                            title = db.value("SELECT title FROM recipes WHERE id = ?", [r["id"]], "")
                            db.insert("nutrition_log", {"user_id": uid, "day": d.isoformat(), "slot": slot, "label": title, "recipe_id": r["id"], "servings": 1, "kcal": n["kcal"], "protein": n["protein"], "carbs": n["carbs"], "fat": n["fat"]})
                        if slot == "dinner" and day < 6 and rnd.random() < 0.15 and wk == 0:
                            db.insert("plan_meals", {"plan_id": pid, "day": day + 1, "slot": "lunch", "recipe_id": r["id"], "servings": 1, "leftover_of": pm, "note": "Leftovers"})
        for i in range(21):
            d2 = (today - timedelta(days=i)).isoformat()
            if rnd.random() < 0.8:
                db.insert("water_log", {"user_id": uid, "day": d2, "glasses": rnd.randint(3, 10)})
        for _ in range(rnd.randint(6, 14)):
            n = rnd.choice(list(ing))
            unit = next(r[2] for r in ING if r[0] == n)
            q = rnd.choice([100, 200, 300, 500]) if unit in ("g", "ml") else rnd.choice([1, 2, 4, 6])
            shelf = next(r[11] for r in ING if r[0] == n)
            db.run("INSERT OR IGNORE INTO pantry_items(household_id, ingredient_id, qty, bought, expires) VALUES (?,?,?,?,?)", [hid, ing[n], q, (today - timedelta(days=rnd.randint(1, 6))).isoformat(), (today + timedelta(days=rnd.randint(-1, min(shelf, 30)))).isoformat()])
        for rid in rnd.sample(recipe_ids, 6):
            db.run("INSERT OR IGNORE INTO favorites(user_id, recipe_id, added) VALUES (?,?,?)", [uid, rid, ts(rnd.randint(1, 100))])
        for rid in rnd.sample(recipe_ids, 4):
            db.run("INSERT OR IGNORE INTO ratings(user_id, recipe_id, stars, comment, created) VALUES (?,?,?,?,?)", [uid, rid, rnd.choice([3, 4, 4, 5, 5, 5]), rnd.choice(COMMENTS), ts(rnd.randint(1, 120))])
        for _ in range(rnd.randint(0, 2)):
            db.insert("nutrition_log", {"user_id": uid, "day": today.isoformat(), "slot": "snack", "label": rnd.choice(["Coffee with milk", "Handful of nuts", "Protein bar", "Fruit"]), "servings": 1, "kcal": rnd.choice([80, 160, 190, 220]), "protein": rnd.choice([2, 6, 12]), "carbs": 14, "fat": 5})
    # grocery lists for the demo cook and a few others
    for uid in [demo] + cooks[1:6]:
        hid = db.value("SELECT household_id FROM users WHERE id = ?", [uid])
        pid = db.value("SELECT id FROM plans WHERE household_id = ? AND week_start = ?", [hid, ws.isoformat()])
        if db.value("SELECT 1 FROM grocery_lists WHERE household_id = ?", [hid], 0):
            continue
        lid = db.insert("grocery_lists", {"household_id": hid, "plan_id": pid, "name": "Week of " + ws.isoformat(), "created": ts(1), "store_id": sid[0]})
        need: dict[int, float] = {}
        for pm in db.rows("SELECT recipe_id, servings FROM plan_meals WHERE plan_id = ? AND leftover_of IS NULL AND cooked = 0", [pid]):
            rs = db.value("SELECT servings FROM recipes WHERE id = ?", [pm["recipe_id"]], 2)
            for x in db.rows("SELECT ingredient_id, qty FROM recipe_ingredients WHERE recipe_id = ?", [pm["recipe_id"]]):
                need[x["ingredient_id"]] = need.get(x["ingredient_id"], 0) + core.scale(x["qty"], rs, pm["servings"])
        for iid, q in need.items():
            unit = db.value("SELECT unit FROM ingredients WHERE id = ?", [iid], "g")
            db.insert("grocery_items", {"list_id": lid, "ingredient_id": iid, "qty": core.pack(q, unit), "checked": 1 if rnd.random() < 0.3 else 0})
    # collections, notifications, activity
    for uid in cooks[:12]:
        cid = db.insert("collections", {"user_id": uid, "name": rnd.choice(["Weeknight winners", "Meal prep", "Guests", "Comfort food"]), "color": rnd.choice(["#4FA8A0", "#5EBD21", "#E16120", "#D10505"])})
        for rid in rnd.sample(recipe_ids, 4):
            db.insert("collection_recipes", {"collection_id": cid, "recipe_id": rid})
    for uid in cooks[:15]:
        for title, body, link in (("Your plan is ready", "This week has meals for every dinner.", "c/plan"), ("Pantry check", "Some items expire within 3 days.", "c/pantry"), ("New recipes this week", "Fresh weeknight ideas are in the library.", "c/recipes")):
            db.insert("notifications", {"user_id": uid, "title": title, "body": body, "link": link, "created": ts(rnd.randint(0, 6)), "read": rnd.choice([0, 1])})
    db.insert("notifications", {"user_id": users[0], "title": "Recipe waiting for review", "body": "Harissa roasted carrots", "link": "o/review", "created": ts(1), "read": 0})
    for _ in range(60):
        db.insert("activity_log", {"at": ts(rnd.randint(1, 60) / 4), "actor_id": rnd.choice(users + cooks[:8]), "action": rnd.choice(["plan.add", "plan.auto", "grocery.build", "meal.cooked", "recipe.draft", "ingredient.save"]), "subject": "", "detail": ""})
    db.connect().commit()
    db.close()


if __name__ == "__main__":
    seed(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "platewise.db"))
    print("Seeded")
