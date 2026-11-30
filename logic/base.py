"""Shared helpers for the PlateWise logic mixins."""

from __future__ import annotations

from typing import Any

from data.database import Database
from logic import core
from logic.exceptions import ValidationError


class BaseMixin:
    db: Database

    def need(self, ok: bool, message: str, rule: str | None = None) -> None:
        if not ok:
            raise ValidationError(message, rule)

    def log(self, actor: int | None, action: str, subject: str = "", detail: str = "") -> None:
        self.db.insert("activity_log", {"at": core.stamp(), "actor_id": actor, "action": action, "subject": subject, "detail": detail})

    def notify(self, user_id: int, title: str, body: str = "", link: str = "") -> None:
        self.db.insert("notifications", {"user_id": user_id, "title": title, "body": body, "link": link, "created": core.stamp(), "read": 0})

    def setting(self, key: str, default: str = "") -> str:
        return str(self.db.value("SELECT value FROM settings WHERE key = ?", [key], default))

    def user(self, uid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM users WHERE id = ?", [uid])
        self.need(row is not None, "Person not found.")
        assert row is not None
        return row

    def is_editor(self, uid: int) -> bool:
        return bool(self.db.value("SELECT 1 FROM users WHERE id = ? AND role IN ('editor','admin')", [uid], 0))

    def is_admin(self, uid: int) -> bool:
        return bool(self.db.value("SELECT 1 FROM users WHERE id = ? AND role = 'admin'", [uid], 0))

    def hid(self, uid: int) -> int:
        h = self.user(uid)["household_id"]
        self.need(h is not None, "This account has no household.")
        return int(h)

    def household(self, hid: int) -> dict[str, Any]:
        row = self.db.row("SELECT * FROM households WHERE id = ?", [hid])
        self.need(row is not None, "Household not found.")
        assert row is not None
        return row

    def household_diets(self, hid: int, uid: int) -> tuple[set[str], set[str]]:
        """Diets and allergies of the cook plus every member (M1, M2)."""
        u = self.user(uid)
        diets = {u["diet"]} - {"any"}
        allergies = core.split(u["allergies"])
        for m in self.db.rows("SELECT diet, allergies FROM members WHERE household_id = ?", [hid]):
            if m["diet"] != "any":
                diets.add(m["diet"])
            allergies |= core.split(m["allergies"])
        return diets, allergies

    def portions(self, hid: int) -> float:
        """M3: the cook counts as 1, each member by portion."""
        return 1.0 + float(self.db.value("SELECT COALESCE(SUM(portion),0) FROM members WHERE household_id = ?", [hid], 0.0))

    def cheapest(self) -> dict[int, float]:
        rows = self.db.rows("SELECT ingredient_id, MIN(price) AS p FROM store_prices GROUP BY ingredient_id")
        return {r["ingredient_id"]: float(r["p"]) for r in rows}

    # ------------------------------------------------------------ recipes
    def recipe_lines(self, rid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT ri.id, ri.qty, ri.note, i.id AS ingredient_id, i.name, i.unit, i.aisle, i.kcal, i.protein, i.carbs, i.fat, i.fiber, i.price, i.allergen, i.diet_block FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id WHERE ri.recipe_id = ? ORDER BY ri.id", [rid])

    def recipe_card(self, r: dict[str, Any], uid: int = 0) -> dict[str, Any]:
        lines = self.recipe_lines(r["id"])
        cheap = self.cheapest()
        priced = [dict(x, price=cheap.get(x["ingredient_id"], x["price"])) for x in lines]
        allergens: set[str] = set()
        blocks: set[str] = set()
        for x in lines:
            allergens |= core.split(x["allergen"])
            blocks |= core.split(x["diet_block"])
        out = dict(r)
        out["nutrition"] = core.nutrition(lines, r["servings"])
        out["cost"] = core.cost(priced, r["servings"])
        out["allergens"] = sorted(allergens)
        out["diets"] = [d for d in core.DIETS if d != "any" and not core.blocked_by_diet(d, blocks)]
        out["tags"] = [t["tag"] for t in self.db.rows("SELECT tag FROM recipe_tags WHERE recipe_id = ? ORDER BY tag", [r["id"]])]
        rt = self.db.row("SELECT ROUND(AVG(stars),1) AS a, COUNT(*) AS n FROM ratings WHERE recipe_id = ?", [r["id"]]) or {}
        out["rating"], out["votes"] = rt.get("a") or 0, rt.get("n") or 0
        out["total_min"] = r["prep_min"] + r["cook_min"]
        out["ingredient_count"] = len(lines)
        if uid:
            out["favorite"] = bool(self.db.value("SELECT 1 FROM favorites WHERE user_id = ? AND recipe_id = ?", [uid, r["id"]], 0))
            u = self.user(uid)
            if u["household_id"]:
                diets, allergies = self.household_diets(int(u["household_id"]), uid)
                out["conflict_allergens"] = sorted(core.allergen_hits(allergies, allergens))
                out["conflict_diets"] = sorted(d for d in diets if core.blocked_by_diet(d, blocks))
        return out
