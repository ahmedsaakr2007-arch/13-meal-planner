"""PlateWiseHub: the one object the UI talks to. Home, search, admin views live here, the rest in the mixins."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from data.database import Database
from logic import core
from logic.grocery import GroceryMixin
from logic.planning import PlanMixin
from logic.recipes import RecipeMixin


class PlateWiseHub(RecipeMixin, PlanMixin, GroceryMixin):
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------ who and lookups
    def who(self) -> dict[str, Any]:
        users = self.db.rows("SELECT u.id, u.name, u.role, u.diet, u.household_id, h.name AS household FROM users u LEFT JOIN households h ON h.id = u.household_id WHERE u.active = 1 ORDER BY CASE u.role WHEN 'admin' THEN 0 WHEN 'editor' THEN 1 ELSE 2 END, u.id")
        return {"staff": [u for u in users if u["role"] != "cook"], "cooks": [u for u in users if u["role"] == "cook"][:40]}

    def lookups(self) -> dict[str, Any]:
        return {"facets": self.facets(), "stores": self.stores(), "settings": {r["key"]: r["value"] for r in self.db.rows("SELECT key, value FROM settings")}, "today": core.today().isoformat(), "week": core.week_start().isoformat()}

    def search(self, uid: int, q: str) -> dict[str, Any]:
        q = q.strip()
        if len(q) < 2:
            return {"recipes": [], "ingredients": [], "pantry": []}
        hid = self.user(uid)["household_id"]
        return {"recipes": self.recipes(uid, q=q)[:6], "ingredients": self.ingredients(q)[:6],
                "pantry": self.db.rows("SELECT p.id, i.name, p.qty, i.unit FROM pantry_items p JOIN ingredients i ON i.id = p.ingredient_id WHERE p.household_id = ? AND i.name LIKE ? LIMIT 5", [hid or 0, f"%{q}%"])}

    # ------------------------------------------------------------ home
    def home(self, uid: int) -> dict[str, Any]:
        pl = self.plan(uid)
        today = core.today()
        idx = (today - date.fromisoformat(pl["plan"]["week_start"])).days
        tonight = [m for m in pl["days"][idx]["meals"]] if 0 <= idx <= 6 else []
        diary = self.diary(uid)
        pantry = self.pantry(uid)
        fav = self.recipes(uid, only_fav=True)[:4]
        picks = [c for c in self.recipes(uid, sort="rating") if not c.get("conflict_allergens") and not c.get("conflict_diets")][:6]
        glist = self.grocery(uid)
        return {"plan": {k: pl[k] for k in ("cost", "budget", "budget_state", "meal_count", "cooked")}, "plan_id": pl["plan"]["id"], "today": tonight, "today_index": idx, "days": pl["days"], "diary": diary,
                "expiring": pantry["expiring"], "ideas": pantry["ideas"][:3], "favorites": fav, "picks": picks,
                "grocery": {"count": glist.get("count", 0), "done": glist.get("done", 0), "total": glist.get("total", 0), "id": (glist.get("list") or {}).get("id", 0)},
                "streak": self._streak(uid), "unread": int(self.db.value("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read = 0", [uid], 0))}

    def _streak(self, uid: int) -> int:
        n, d = 0, core.today()
        while self.db.value("SELECT 1 FROM nutrition_log WHERE user_id = ? AND day = ?", [uid, d.isoformat()], 0):
            n += 1
            d -= timedelta(days=1)
        return n

    def notifications(self, uid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 60", [uid])

    def read_notifications(self, uid: int) -> dict[str, Any]:
        self.db.run("UPDATE notifications SET read = 1 WHERE user_id = ?", [uid])
        return {"ok": True}

    # ------------------------------------------------------------ admin dashboard and reports
    def _days(self, n: int) -> list[str]:
        t = core.today()
        return [(t - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]

    def dashboard(self) -> dict[str, Any]:
        days = self._days(14)
        cooked = {r["d"]: r["n"] for r in self.db.rows("SELECT day AS d, COUNT(*) AS n FROM nutrition_log WHERE day >= ? GROUP BY day", [days[0]])}
        return {"kpi": {"recipes": self.db.value("SELECT COUNT(*) FROM recipes WHERE status = 'published'", [], 0), "pending": self.db.value("SELECT COUNT(*) FROM recipes WHERE status = 'pending'", [], 0),
                        "cooks": self.db.value("SELECT COUNT(*) FROM users WHERE role = 'cook' AND active = 1", [], 0), "households": self.db.value("SELECT COUNT(*) FROM households", [], 0),
                        "plans": self.db.value("SELECT COUNT(*) FROM plans WHERE week_start >= ?", [core.stamp(core.now() - timedelta(days=30))[:10]], 0), "cooked_week": self.db.value("SELECT COUNT(*) FROM plan_meals WHERE cooked = 1", [], 0),
                        "avg_rating": round(float(self.db.value("SELECT AVG(stars) FROM ratings", [], 0.0)), 2), "ratings": self.db.value("SELECT COUNT(*) FROM ratings", [], 0), "pantry_expiring": self.db.value("SELECT COUNT(*) FROM pantry_items WHERE expires IS NOT NULL AND expires <> '' AND expires <= ?", [(core.today() + timedelta(days=3)).isoformat()], 0)},
                "trend": {"days": days, "logged": [cooked.get(d, 0) for d in days]},
                "by_meal": self.db.rows("SELECT meal AS name, COUNT(*) AS n FROM recipes WHERE status = 'published' GROUP BY meal ORDER BY n DESC"),
                "by_cuisine": self.db.rows("SELECT cuisine AS name, COUNT(*) AS n FROM recipes WHERE status = 'published' GROUP BY cuisine ORDER BY n DESC"),
                "top": self.db.rows("SELECT r.id, r.title, COUNT(*) AS cooked FROM plan_meals p JOIN recipes r ON r.id = p.recipe_id WHERE p.cooked = 1 AND r.status = 'published' GROUP BY p.recipe_id ORDER BY cooked DESC, r.title LIMIT 8"),
                "best": self.db.rows("SELECT r.id, r.title, ROUND(AVG(g.stars),1) AS rating, COUNT(*) AS votes FROM ratings g JOIN recipes r ON r.id = g.recipe_id GROUP BY r.id HAVING votes >= 3 ORDER BY rating DESC, votes DESC LIMIT 6")}

    def reports(self) -> dict[str, Any]:
        return {"diets": self.db.rows("SELECT diet AS name, COUNT(*) AS n FROM users WHERE role = 'cook' GROUP BY diet ORDER BY n DESC"),
                "allergies": self._allergy_counts(),
                "budget": self.db.rows("SELECT h.name, h.weekly_budget AS budget FROM households h ORDER BY h.weekly_budget DESC LIMIT 10"),
                "aisles": self.db.rows("SELECT i.aisle AS name, COUNT(*) AS n FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id GROUP BY i.aisle ORDER BY n DESC"),
                "ingredients": self.db.rows("SELECT i.name, COUNT(*) AS n FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id GROUP BY i.id ORDER BY n DESC LIMIT 10"),
                "stores": [{"name": s["name"], "n": round(float(self.db.value("SELECT AVG(price) FROM store_prices WHERE store_id = ?", [s["id"]], 0)), 2)} for s in self.stores()],
                "rating_spread": [{"name": f"{k} stars", "n": self.db.value("SELECT COUNT(*) FROM ratings WHERE stars = ?", [k], 0)} for k in range(1, 6)],
                "unrated": self.db.rows("SELECT r.id, r.title FROM recipes r WHERE r.status = 'published' AND r.id NOT IN (SELECT recipe_id FROM ratings) ORDER BY r.views DESC LIMIT 10"),
                "quick": self.db.value("SELECT COUNT(*) FROM recipes WHERE status = 'published' AND prep_min + cook_min <= 30", [], 0)}

    def _allergy_counts(self) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        for r in self.db.rows("SELECT allergies FROM users WHERE role = 'cook' UNION ALL SELECT allergies FROM members"):
            for a in core.split(r["allergies"]):
                counts[a] = counts.get(a, 0) + 1
        return [{"name": k, "n": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]

    def people(self, text: str = "") -> list[dict[str, Any]]:
        where, args = "", []
        if text:
            where, args = "WHERE u.name LIKE ? OR u.email LIKE ?", [f"%{text}%", f"%{text}%"]
        return self.db.rows(f"SELECT u.id, u.name, u.email, u.role, u.diet, u.allergies, u.active, h.name AS household, (SELECT COUNT(*) FROM nutrition_log n WHERE n.user_id = u.id) AS logged, (SELECT COUNT(*) FROM recipes r WHERE r.author_id = u.id) AS recipes FROM users u LEFT JOIN households h ON h.id = u.household_id {where} ORDER BY u.id LIMIT 300", args)

    def set_user(self, actor: int, uid: int, field: str, value: Any) -> dict[str, Any]:
        self.need(self.is_admin(actor), "Only an admin can change an account.")
        self.need(field in ("active", "role"), "Unknown field.")
        if field == "role":
            self.need(value in ("cook", "editor", "admin"), "Unknown role.")
            self.need(not (uid == actor and value != "admin"), "You cannot remove your own admin role.")
        else:
            value = 1 if value else 0
        self.db.update("users", uid, {field: value})
        self.log(actor, "user." + field, str(uid), str(value))
        return {"ok": True}

    def save_ingredient(self, actor: int, data: dict[str, Any]) -> dict[str, Any]:
        self.need(self.is_editor(actor), "Only editors and admins change the ingredient catalog.")
        name = str(data.get("name", "")).strip()
        self.need(len(name) >= 2, "Give the ingredient a name.")
        self.need(data.get("aisle") in core.AISLES, "Choose an aisle.")
        self.need(data.get("unit") in ("g", "ml", "pc", "tbsp", "tsp", "cup"), "Choose a unit.")
        vals = {"name": name, "aisle": data["aisle"], "unit": data["unit"], "kcal": float(data.get("kcal") or 0), "protein": float(data.get("protein") or 0), "carbs": float(data.get("carbs") or 0), "fat": float(data.get("fat") or 0),
                "fiber": float(data.get("fiber") or 0), "price": float(data.get("price") or 0), "allergen": str(data.get("allergen", "")), "diet_block": str(data.get("diet_block", "")), "shelf_days": int(data.get("shelf_days") or 7)}
        self.need(vals["price"] >= 0 and vals["kcal"] >= 0, "Price and calories cannot be negative.")
        if data.get("id"):
            self.db.update("ingredients", int(data["id"]), vals)
            iid = int(data["id"])
        else:
            self.need(not self.db.value("SELECT 1 FROM ingredients WHERE name = ?", [name], 0), "That ingredient exists.")
            iid = self.db.insert("ingredients", vals)
            for s in self.stores():
                self.db.insert("store_prices", {"store_id": s["id"], "ingredient_id": iid, "price": round(vals["price"] * s["factor"], 4)})
        self.log(actor, "ingredient.save", name)
        return {"id": iid}

    def save_store_price(self, actor: int, store_id: int, ingredient_id: int, price: float) -> dict[str, Any]:
        self.need(self.is_admin(actor), "Only an admin changes store prices.")
        self.need(float(price) >= 0, "A price cannot be negative.")
        self.db.run("INSERT INTO store_prices(store_id, ingredient_id, price) VALUES (?,?,?) ON CONFLICT(store_id, ingredient_id) DO UPDATE SET price = excluded.price", [store_id, ingredient_id, float(price)])
        return {"ok": True}

    def save_settings(self, actor: int, values: dict[str, Any]) -> dict[str, Any]:
        self.need(self.is_admin(actor), "Only an admin can change settings.")
        for k in ("app_name", "default_budget", "currency"):
            if k in values:
                v = str(values[k]).strip()
                if k == "default_budget":
                    self.need(v.replace(".", "", 1).isdigit() and 20 <= float(v) <= 2000, "The default budget is 20 to 2000.")
                self.db.run("INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [k, v])
        self.log(actor, "settings.save")
        return self.lookups()["settings"]

    def activity(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT a.*, u.name AS actor FROM activity_log a LEFT JOIN users u ON u.id = a.actor_id ORDER BY a.id DESC LIMIT 200")
