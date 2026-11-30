"""Grocery list, pantry, stores and household members (M8-M10, M12, M20)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from logic import core
from logic.base import BaseMixin


class GroceryMixin(BaseMixin):
    def build_list(self, uid: int, plan_id: int, use_pantry: bool = True) -> dict[str, Any]:
        hid = self.hid(uid)
        p = self.db.row("SELECT * FROM plans WHERE id = ?", [plan_id])
        self.need(p is not None and p["household_id"] == hid, "That is not your plan.")
        assert p is not None
        meals = self.db.rows("SELECT * FROM plan_meals WHERE plan_id = ? AND leftover_of IS NULL AND cooked = 0", [plan_id])
        self.need(bool(meals), "Plan at least one meal that is not cooked yet.")
        need: dict[int, float] = {}
        for m in meals:
            r = self.db.row("SELECT servings FROM recipes WHERE id = ?", [m["recipe_id"]])
            assert r is not None
            for x in self.recipe_lines(m["recipe_id"]):
                need[x["ingredient_id"]] = need.get(x["ingredient_id"], 0.0) + core.scale(x["qty"], r["servings"], m["servings"])
        old = self.db.row("SELECT id FROM grocery_lists WHERE plan_id = ?", [plan_id])
        if old:
            keep = self.db.rows("SELECT ingredient_id, qty FROM grocery_items WHERE list_id = ? AND manual = 1", [old["id"]])
            self.db.run("DELETE FROM grocery_lists WHERE id = ?", [old["id"]])
        else:
            keep = []
        lid = self.db.insert("grocery_lists", {"household_id": hid, "plan_id": plan_id, "name": "Week of " + p["week_start"], "created": core.stamp()})
        for ing_id, qty in need.items():
            ing = self.db.row("SELECT unit FROM ingredients WHERE id = ?", [ing_id])
            assert ing is not None
            have = 0.0
            if use_pantry:
                have = min(qty, float(self.db.value("SELECT qty FROM pantry_items WHERE household_id = ? AND ingredient_id = ?", [hid, ing_id], 0.0)))
            buy = core.pack(qty - have, ing["unit"]) if qty - have > 0.001 else 0
            self.db.insert("grocery_items", {"list_id": lid, "ingredient_id": ing_id, "qty": buy, "from_pantry": round(have, 2), "checked": 1 if buy == 0 else 0})
        for k in keep:
            self.add_item(uid, lid, k["ingredient_id"], k["qty"])
        self.log(uid, "grocery.build", str(lid))
        return self.grocery(uid, lid)

    def lists(self, uid: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT l.*, (SELECT COUNT(*) FROM grocery_items i WHERE i.list_id = l.id) AS items, (SELECT COUNT(*) FROM grocery_items i WHERE i.list_id = l.id AND i.checked = 1) AS done FROM grocery_lists l WHERE l.household_id = ? ORDER BY l.id DESC", [self.hid(uid)])

    def grocery(self, uid: int, list_id: int = 0, store_id: int = 0) -> dict[str, Any]:
        hid = self.hid(uid)
        lst = self.db.row("SELECT * FROM grocery_lists WHERE id = ?", [list_id]) if list_id else self.db.row("SELECT * FROM grocery_lists WHERE household_id = ? ORDER BY id DESC LIMIT 1", [hid])
        if lst is None:
            return {"list": None, "aisles": [], "total": 0, "stores": self.stores()}
        self.need(lst["household_id"] == hid, "That is not your list.")
        sid = store_id or lst["store_id"] or 0
        prices = {r["ingredient_id"]: r["price"] for r in self.db.rows("SELECT ingredient_id, price FROM store_prices WHERE store_id = ?", [sid])} if sid else {}
        rows = self.db.rows("SELECT gi.*, i.name, i.unit, i.aisle, i.price FROM grocery_items gi JOIN ingredients i ON i.id = gi.ingredient_id WHERE gi.list_id = ? ORDER BY i.name", [lst["id"]])
        aisles: dict[str, list[dict[str, Any]]] = {}
        total = 0.0
        for r in rows:
            unit_price = prices.get(r["ingredient_id"], r["price"])
            r["cost"] = round(unit_price * r["qty"], 2)
            r["label"] = core.fmt_qty(r["qty"], r["unit"]) if r["qty"] else "in pantry"
            total += r["cost"] if not r["checked"] or r["qty"] else 0
            aisles.setdefault(r["aisle"], []).append(r)
        order = [a for a in core.AISLES if a in aisles] + [a for a in aisles if a not in core.AISLES]
        return {"list": lst, "aisles": [{"aisle": a, "color": core.AISLE_COLORS.get(a, "#4FA8A0"), "items": aisles[a], "done": sum(1 for i in aisles[a] if i["checked"])} for a in order],
                "total": round(total, 2), "count": len(rows), "done": sum(1 for r in rows if r["checked"]), "stores": self.stores(), "store_id": sid}

    def stores(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM stores ORDER BY id")

    def compare_stores(self, uid: int, list_id: int) -> list[dict[str, Any]]:
        lst = self.db.row("SELECT * FROM grocery_lists WHERE id = ?", [list_id])
        self.need(lst is not None and lst["household_id"] == self.hid(uid), "That is not your list.")
        items = self.db.rows("SELECT ingredient_id, qty FROM grocery_items WHERE list_id = ? AND qty > 0", [list_id])
        out = []
        for s in self.stores():
            tot = 0.0
            for it in items:
                pr = self.db.value("SELECT price FROM store_prices WHERE store_id = ? AND ingredient_id = ?", [s["id"], it["ingredient_id"]], 0.0)
                tot += float(pr) * it["qty"]
            out.append({"id": s["id"], "name": s["name"], "kind": s["kind"], "color": s["color"], "total": round(tot, 2)})
        best = min((o["total"] for o in out), default=0)
        for o in out:
            o["best"] = o["total"] == best
            o["saving_vs_dearest"] = round(max(x["total"] for x in out) - o["total"], 2)
        return sorted(out, key=lambda o: o["total"])

    def set_store(self, uid: int, list_id: int, store_id: int) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM grocery_lists WHERE id = ? AND household_id = ?", [list_id, self.hid(uid)], 0), "That is not your list.")
        self.db.update("grocery_lists", list_id, {"store_id": store_id})
        return {"ok": True}

    def check_item(self, uid: int, item_id: int, checked: bool) -> dict[str, Any]:
        it = self.db.row("SELECT gi.*, l.household_id FROM grocery_items gi JOIN grocery_lists l ON l.id = gi.list_id WHERE gi.id = ?", [item_id])
        self.need(it is not None and it["household_id"] == self.hid(uid), "That is not your item.")
        self.db.update("grocery_items", item_id, {"checked": 1 if checked else 0})
        return {"ok": True}

    def add_item(self, uid: int, list_id: int, ingredient_id: int, qty: float) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM grocery_lists WHERE id = ? AND household_id = ?", [list_id, self.hid(uid)], 0), "That is not your list.")
        self.need(float(qty) > 0, "The amount must be above zero.")
        ing = self.db.row("SELECT * FROM ingredients WHERE id = ?", [ingredient_id])
        self.need(ing is not None, "Ingredient not found.")
        assert ing is not None
        ex = self.db.row("SELECT * FROM grocery_items WHERE list_id = ? AND ingredient_id = ?", [list_id, ingredient_id])
        if ex:
            self.db.update("grocery_items", ex["id"], {"qty": ex["qty"] + core.pack(float(qty), ing["unit"]), "checked": 0})
            return {"id": ex["id"]}
        return {"id": self.db.insert("grocery_items", {"list_id": list_id, "ingredient_id": ingredient_id, "qty": core.pack(float(qty), ing["unit"]), "manual": 1})}

    def remove_item(self, uid: int, item_id: int) -> dict[str, Any]:
        it = self.db.row("SELECT gi.id, l.household_id FROM grocery_items gi JOIN grocery_lists l ON l.id = gi.list_id WHERE gi.id = ?", [item_id])
        self.need(it is not None and it["household_id"] == self.hid(uid), "That is not your item.")
        self.db.run("DELETE FROM grocery_items WHERE id = ?", [item_id])
        return {"ok": True}

    def finish_shopping(self, uid: int, list_id: int) -> dict[str, Any]:
        """Checked items move into the pantry with their shelf life."""
        hid = self.hid(uid)
        self.need(self.db.value("SELECT 1 FROM grocery_lists WHERE id = ? AND household_id = ?", [list_id, hid], 0), "That is not your list.")
        moved = 0
        for it in self.db.rows("SELECT gi.*, i.shelf_days FROM grocery_items gi JOIN ingredients i ON i.id = gi.ingredient_id WHERE gi.list_id = ? AND gi.checked = 1 AND gi.qty > 0", [list_id]):
            exp = (core.today() + timedelta(days=int(it["shelf_days"]))).isoformat()
            self.db.run("INSERT INTO pantry_items(household_id, ingredient_id, qty, bought, expires) VALUES (?,?,?,?,?) ON CONFLICT(household_id, ingredient_id) DO UPDATE SET qty = qty + excluded.qty, bought = excluded.bought, expires = excluded.expires",
                        [hid, it["ingredient_id"], it["qty"], core.today().isoformat(), exp])
            moved += 1
        self.db.update("grocery_lists", list_id, {"status": "done"})
        self.log(uid, "grocery.done", str(list_id), f"{moved} items")
        return {"moved": moved}

    # ------------------------------------------------------------ pantry (M9, M12)
    def pantry(self, uid: int) -> dict[str, Any]:
        hid = self.hid(uid)
        rows = self.db.rows("SELECT p.*, i.name, i.unit, i.aisle FROM pantry_items p JOIN ingredients i ON i.id = p.ingredient_id WHERE p.household_id = ? ORDER BY CASE WHEN p.expires IS NULL OR p.expires = '' THEN 1 ELSE 0 END, p.expires, i.name", [hid])
        soon = []
        for r in rows:
            r["expiring"] = core.expiring(r["expires"])
            r["label"] = core.fmt_qty(r["qty"], r["unit"])
            r["days_left"] = (date.fromisoformat(r["expires"]) - core.today()).days if r["expires"] else None
            if r["expiring"]:
                soon.append(r["ingredient_id"])
        ideas = []
        if soon:
            ids = ",".join(str(i) for i in soon)
            for rr in self.db.rows(f"SELECT r.*, COUNT(*) AS hit FROM recipes r JOIN recipe_ingredients ri ON ri.recipe_id = r.id WHERE r.status = 'published' AND ri.ingredient_id IN ({ids}) GROUP BY r.id ORDER BY hit DESC, r.views DESC LIMIT 6"):
                ideas.append(self.recipe_card(rr, uid) | {"uses": rr["hit"]})
        return {"items": rows, "expiring": len(soon), "ideas": ideas, "value": round(sum(r["qty"] * float(self.db.value("SELECT price FROM ingredients WHERE id = ?", [r["ingredient_id"]], 0)) for r in rows), 2)}

    def pantry_set(self, uid: int, ingredient_id: int, qty: float, expires: str = "") -> dict[str, Any]:
        hid = self.hid(uid)
        self.need(self.db.value("SELECT 1 FROM ingredients WHERE id = ?", [ingredient_id], 0), "Ingredient not found.")
        self.need(float(qty) >= 0, "The amount cannot be negative.")
        if expires:
            self.need(len(expires) == 10 and expires[4] == "-", "Use an expiry like 2026-12-31.")
        if float(qty) == 0:
            self.db.run("DELETE FROM pantry_items WHERE household_id = ? AND ingredient_id = ?", [hid, ingredient_id])
            return {"ok": True}
        self.db.run("INSERT INTO pantry_items(household_id, ingredient_id, qty, bought, expires) VALUES (?,?,?,?,?) ON CONFLICT(household_id, ingredient_id) DO UPDATE SET qty = excluded.qty, expires = excluded.expires",
                    [hid, ingredient_id, float(qty), core.today().isoformat(), expires or None])
        return {"ok": True}

    def ingredients(self, q: str = "") -> list[dict[str, Any]]:
        if q:
            return self.db.rows("SELECT * FROM ingredients WHERE name LIKE ? ORDER BY name LIMIT 60", [f"%{q}%"])
        return self.db.rows("SELECT * FROM ingredients ORDER BY aisle, name")

    # ------------------------------------------------------------ household (M20)
    def household_view(self, uid: int) -> dict[str, Any]:
        hid = self.hid(uid)
        h = self.household(hid)
        return {"household": h, "members": self.db.rows("SELECT * FROM members WHERE household_id = ? ORDER BY id", [hid]), "portions": self.portions(hid), "me": self.user(uid)}

    def save_member(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        hid = self.hid(uid)
        name = str(data.get("name", "")).strip()
        self.need(len(name) >= 2, "Give the member a name.")
        portion = float(data.get("portion") or 1)
        self.need(0.5 <= portion <= 2.0, "A portion is 0.5 to 2.0.", "M20")
        diet = str(data.get("diet") or "any")
        self.need(diet in core.DIETS, "Unknown diet.")
        al = core.split(str(data.get("allergies", "")))
        self.need(al <= set(core.ALLERGENS), "Unknown allergen. Use: " + ", ".join(core.ALLERGENS) + ".")
        vals = {"name": name, "diet": diet, "allergies": ", ".join(sorted(al)), "portion": portion}
        if data.get("id"):
            self.need(self.db.value("SELECT 1 FROM members WHERE id = ? AND household_id = ?", [int(data["id"]), hid], 0), "That is not your member.")
            self.db.update("members", int(data["id"]), vals)
            return {"id": int(data["id"])}
        self.need(self.db.value("SELECT COUNT(*) FROM members WHERE household_id = ?", [hid], 0) < core.MAX_MEMBERS, f"A household has at most {core.MAX_MEMBERS} members.", "M20")
        return {"id": self.db.insert("members", dict(vals, household_id=hid))}

    def remove_member(self, uid: int, mid: int) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM members WHERE id = ? AND household_id = ?", [mid, self.hid(uid)], 0), "That is not your member.")
        self.db.run("DELETE FROM members WHERE id = ?", [mid])
        return {"ok": True}

    def save_budget(self, uid: int, budget: float) -> dict[str, Any]:
        self.need(20 <= float(budget) <= 2000, "A weekly budget is 20 to 2000.")
        self.db.update("households", self.hid(uid), {"weekly_budget": float(budget)})
        return {"ok": True}
