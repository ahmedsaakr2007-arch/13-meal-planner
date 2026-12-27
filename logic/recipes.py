"""Recipes: library search, detail, favourites, ratings, collections, authoring and review (M1-M2, M17-M18)."""

from __future__ import annotations

from typing import Any

from logic import core
from logic.base import BaseMixin


class RecipeMixin(BaseMixin):
    def cooked_counts(self) -> dict[int, int]:
        """How many times each recipe was actually cooked, from plan_meals.cooked."""
        return {int(r["recipe_id"]): int(r["n"]) for r in self.db.rows("SELECT recipe_id, COUNT(*) AS n FROM plan_meals WHERE cooked = 1 GROUP BY recipe_id")}

    def recipes(self, uid: int, q: str = "", meal: str = "", cuisine: str = "", tag: str = "", diet: str = "", max_min: int = 0, sort: str = "popular", only_fav: bool = False, include_all: bool = False) -> list[dict[str, Any]]:
        where, args = ["r.status = 'published'"] if not include_all else ["1=1"], []
        if q:
            where.append("(r.title LIKE ? OR r.description LIKE ? OR r.id IN (SELECT ri.recipe_id FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id WHERE i.name LIKE ?))")
            args += [f"%{q}%"] * 3
        if meal:
            where.append("r.meal = ?"); args.append(meal)
        if cuisine:
            where.append("r.cuisine = ?"); args.append(cuisine)
        if tag:
            where.append("r.id IN (SELECT recipe_id FROM recipe_tags WHERE tag = ?)"); args.append(tag)
        if max_min:
            where.append("r.prep_min + r.cook_min <= ?"); args.append(max_min)
        if only_fav:
            where.append("r.id IN (SELECT recipe_id FROM favorites WHERE user_id = ?)"); args.append(uid)
        rows = self.db.rows(f"SELECT r.* FROM recipes r WHERE {' AND '.join(where)} ORDER BY r.title, r.id LIMIT 400", args)
        cards = [self.recipe_card(r, uid) for r in rows]
        if diet and diet != "any":
            cards = [c for c in cards if diet in c["diets"]]
        cooked = self.cooked_counts()
        for c in cards:
            c["cooked"] = cooked.get(c["id"], 0)
        keys = {"popular": lambda c: (-c["cooked"], c["title"]), "rating": lambda c: (-c["rating"], -c["votes"]), "quick": lambda c: c["total_min"], "cheap": lambda c: c["cost"], "protein": lambda c: -c["nutrition"]["protein"], "new": lambda c: -c["id"]}
        cards.sort(key=keys.get(sort, keys["popular"]))
        return cards

    def recipe(self, uid: int, rid: int, servings: float = 0) -> dict[str, Any]:
        r = self.db.row("SELECT * FROM recipes WHERE id = ?", [rid])
        self.need(r is not None, "Recipe not found.")
        assert r is not None
        self.need(r["status"] == "published" or self.is_editor(uid) or r["author_id"] == uid, "That recipe is not published.")
        card = self.recipe_card(r, uid)
        want = servings or float(r["servings"])
        card["scaled_servings"] = want
        card["ingredients"] = [dict(x, qty_scaled=round(core.scale(x["qty"], r["servings"], want), 2), label=core.fmt_qty(core.scale(x["qty"], r["servings"], want), x["unit"])) for x in self.recipe_lines(rid)]
        card["steps"] = self.db.rows("SELECT pos, text, timer_min FROM recipe_steps WHERE recipe_id = ? ORDER BY pos", [rid])
        card["reviews"] = self.db.rows("SELECT g.stars, g.comment, g.created, u.name FROM ratings g JOIN users u ON u.id = g.user_id WHERE g.recipe_id = ? ORDER BY g.id DESC LIMIT 12", [rid])
        card["author"] = self.db.value("SELECT name FROM users WHERE id = ?", [r["author_id"]], "PlateWise kitchen")
        card["similar"] = [self.recipe_card(x, uid) for x in self.db.rows("SELECT * FROM recipes WHERE status = 'published' AND cuisine = ? AND id <> ? ORDER BY (SELECT COUNT(*) FROM plan_meals p WHERE p.recipe_id = recipes.id AND p.cooked = 1) DESC, title LIMIT 4", [r["cuisine"], rid])]
        self.db.run("UPDATE recipes SET views = views + 1 WHERE id = ?", [rid])
        return card

    def facets(self) -> dict[str, Any]:
        return {"cuisines": [x["cuisine"] for x in self.db.rows("SELECT DISTINCT cuisine FROM recipes WHERE status = 'published' ORDER BY cuisine")],
                "tags": [x["tag"] for x in self.db.rows("SELECT tag, COUNT(*) n FROM recipe_tags GROUP BY tag ORDER BY n DESC LIMIT 16")],
                "slots": core.SLOTS, "diets": core.DIETS, "allergens": core.ALLERGENS, "aisles": core.AISLES, "aisle_colors": core.AISLE_COLORS}

    def toggle_favorite(self, uid: int, rid: int) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM recipes WHERE id = ?", [rid], 0), "Recipe not found.")
        if self.db.value("SELECT 1 FROM favorites WHERE user_id = ? AND recipe_id = ?", [uid, rid], 0):
            self.db.run("DELETE FROM favorites WHERE user_id = ? AND recipe_id = ?", [uid, rid])
            return {"favorite": False}
        self.db.insert("favorites", {"user_id": uid, "recipe_id": rid, "added": core.stamp()})
        return {"favorite": True}

    def rate(self, uid: int, rid: int, stars: int, comment: str = "") -> dict[str, Any]:
        self.need(1 <= int(stars) <= 5, "Pick 1 to 5 stars.")
        self.need(self.db.value("SELECT 1 FROM plan_meals pm JOIN plans p ON p.id = pm.plan_id WHERE pm.recipe_id = ? AND pm.cooked = 1 AND p.household_id = ?", [rid, self.hid(uid)], 0)
                  or self.db.value("SELECT 1 FROM nutrition_log WHERE user_id = ? AND recipe_id = ?", [uid, rid], 0), "Cook the recipe first, then rate it.", "M17")
        self.db.run("INSERT INTO ratings(user_id, recipe_id, stars, comment, created) VALUES (?,?,?,?,?) ON CONFLICT(user_id, recipe_id) DO UPDATE SET stars = excluded.stars, comment = excluded.comment, created = excluded.created",
                    [uid, rid, int(stars), comment.strip()[:300], core.stamp()])
        return {"ok": True}

    # ------------------------------------------------------------ collections
    def collections(self, uid: int) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT * FROM collections WHERE user_id = ? ORDER BY id", [uid])
        for c in rows:
            c["recipes"] = [self.recipe_card(r, uid) for r in self.db.rows("SELECT r.* FROM recipes r JOIN collection_recipes cr ON cr.recipe_id = r.id WHERE cr.collection_id = ? ORDER BY r.title", [c["id"]])]
        return rows

    def add_collection(self, uid: int, name: str, color: str = "#4FA8A0") -> dict[str, Any]:
        name = name.strip()
        self.need(len(name) >= 2, "Give the collection a name.")
        self.need(not self.db.value("SELECT 1 FROM collections WHERE user_id = ? AND name = ?", [uid, name], 0), "You already have that collection.")
        cid = self.db.insert("collections", {"user_id": uid, "name": name, "color": color or "#4FA8A0"})
        return {"id": cid}

    def collect(self, uid: int, cid: int, rid: int, add: bool = True) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM collections WHERE id = ? AND user_id = ?", [cid, uid], 0), "That is not your collection.")
        if add:
            self.db.run("INSERT OR IGNORE INTO collection_recipes(collection_id, recipe_id) VALUES (?,?)", [cid, rid])
        else:
            self.db.run("DELETE FROM collection_recipes WHERE collection_id = ? AND recipe_id = ?", [cid, rid])
        return {"ok": True}

    # ------------------------------------------------------------ authoring and review (M18)
    def save_recipe(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        self.need(self.is_editor(uid), "Only editors and admins write recipes.")
        title = str(data.get("title", "")).strip()
        lines = [x for x in data.get("ingredients", []) if int(x.get("ingredient_id") or 0) and float(x.get("qty") or 0) > 0]
        steps = [str(x.get("text", "")).strip() for x in data.get("steps", []) if str(x.get("text", "")).strip()]
        publish = bool(data.get("submit"))
        if publish:
            reason = core.valid_recipe(title, len(lines), len(steps))
            self.need(reason is None, reason or "", "M18")
        else:
            self.need(len(title) >= 2, "Give the recipe a title.")
        self.need(data.get("meal") in core.SLOTS, "Choose a meal.")
        self.need(1 <= int(data.get("servings") or 0) <= 24, "Servings are 1 to 24.")
        status = "pending" if publish else "draft"
        values = {"title": title, "cuisine": str(data.get("cuisine") or "Home").strip(), "meal": data["meal"], "servings": int(data["servings"]), "prep_min": int(data.get("prep_min") or 10),
                  "cook_min": int(data.get("cook_min") or 15), "difficulty": str(data.get("difficulty") or "Easy"), "description": str(data.get("description", ""))[:400], "status": status}
        if data.get("id"):
            rid = int(data["id"])
            old = self.db.row("SELECT author_id FROM recipes WHERE id = ?", [rid])
            self.need(old is not None and (old["author_id"] == uid or self.is_admin(uid)), "You can edit only your own recipes.")
            self.db.update("recipes", rid, values)
            self.db.run("DELETE FROM recipe_ingredients WHERE recipe_id = ?", [rid]); self.db.run("DELETE FROM recipe_steps WHERE recipe_id = ?", [rid]); self.db.run("DELETE FROM recipe_tags WHERE recipe_id = ?", [rid])
        else:
            rid = self.db.insert("recipes", dict(values, author_id=uid, created=core.stamp()))
        for x in lines:
            self.db.insert("recipe_ingredients", {"recipe_id": rid, "ingredient_id": int(x["ingredient_id"]), "qty": float(x["qty"]), "note": str(x.get("note", ""))})
        for n, t in enumerate(steps, 1):
            self.db.insert("recipe_steps", {"recipe_id": rid, "pos": n, "text": t, "timer_min": 0})
        for t in core.split(str(data.get("tags", ""))):
            self.db.run("INSERT OR IGNORE INTO recipe_tags(recipe_id, tag) VALUES (?,?)", [rid, t])
        self.log(uid, "recipe.submit" if publish else "recipe.draft", title)
        if publish:
            for a in self.db.rows("SELECT id FROM users WHERE role = 'admin'"):
                self.notify(a["id"], "Recipe waiting for review", title, "o/review")
        return {"id": rid, "status": status}

    def review_queue(self) -> list[dict[str, Any]]:
        return [self.recipe_card(r) | {"author": self.db.value("SELECT name FROM users WHERE id = ?", [r["author_id"]], "")} for r in self.db.rows("SELECT * FROM recipes WHERE status = 'pending' ORDER BY id")]

    def my_recipes(self, uid: int) -> list[dict[str, Any]]:
        cooked = self.cooked_counts()
        cards = [self.recipe_card(r) for r in self.db.rows("SELECT * FROM recipes WHERE author_id = ? ORDER BY id DESC", [uid])]
        for c in cards:
            c["cooked"] = cooked.get(c["id"], 0)
        return cards

    def set_recipe_status(self, uid: int, rid: int, status: str) -> dict[str, Any]:
        self.need(self.is_admin(uid), "Only an admin publishes or hides recipes.")
        self.need(status in ("published", "hidden", "draft"), "Unknown status.")
        r = self.db.row("SELECT * FROM recipes WHERE id = ?", [rid])
        self.need(r is not None, "Recipe not found.")
        assert r is not None
        if status == "published":
            reason = core.valid_recipe(r["title"], len(self.recipe_lines(rid)), int(self.db.value("SELECT COUNT(*) FROM recipe_steps WHERE recipe_id = ?", [rid], 0)))
            self.need(reason is None, reason or "", "M18")
        self.db.update("recipes", rid, {"status": status})
        if r["author_id"]:
            self.notify(r["author_id"], f"Your recipe was {status}", r["title"], "o/mine")
        self.log(uid, "recipe." + status, r["title"])
        return {"ok": True}
