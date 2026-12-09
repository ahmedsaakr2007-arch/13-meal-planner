"""Weekly plan, auto-plan, leftovers, cooking and the nutrition diary (M3, M6, M7, M11, M13-M16, M19)."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

from logic import core
from logic.base import BaseMixin


class PlanMixin(BaseMixin):
    def _plan_row(self, uid: int, week: str) -> dict[str, Any]:
        hid = self.hid(uid)
        try:
            ws = core.week_start(date.fromisoformat(week)) if week else core.week_start()
        except ValueError:
            self.need(False, "Use a week start like 2026-11-23.")
            raise
        row = self.db.row("SELECT * FROM plans WHERE household_id = ? AND week_start = ?", [hid, ws.isoformat()])
        if row is None:
            pid = self.db.insert("plans", {"household_id": hid, "week_start": ws.isoformat(), "status": "draft", "created_by": uid})
            row = self.db.row("SELECT * FROM plans WHERE id = ?", [pid])
        assert row is not None
        return row

    def plan(self, uid: int, week: str = "") -> dict[str, Any]:
        p = self._plan_row(uid, week)
        u = self.user(uid)
        hid = int(p["household_id"])
        h = self.household(hid)
        meals = self.db.rows("SELECT * FROM plan_meals WHERE plan_id = ? ORDER BY day, id", [p["id"]])
        days: list[dict[str, Any]] = [{"day": d, "date": (date.fromisoformat(p["week_start"]) + timedelta(days=d)).isoformat(), "meals": [], "kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "cost": 0.0} for d in range(7)]
        cache: dict[int, dict[str, Any]] = {}
        total = 0.0
        for m in meals:
            rc = cache.get(m["recipe_id"]) or cache.setdefault(m["recipe_id"], self.recipe_card(self.db.row("SELECT * FROM recipes WHERE id = ?", [m["recipe_id"]]) or {}, uid))
            d = days[m["day"]]
            share = 1.0 if m["leftover_of"] else 1.0
            d["meals"].append(dict(m, title=rc["title"], cuisine=rc["cuisine"], total_min=rc["total_min"], nutrition=rc["nutrition"], cost=round(rc["cost"] * m["servings"], 2), conflict=rc.get("conflict_allergens", []) + rc.get("conflict_diets", [])))
            for k in ("kcal", "protein", "carbs", "fat"):
                d[k] += rc["nutrition"][k] * share
            c = 0.0 if m["leftover_of"] else rc["cost"] * m["servings"]
            d["cost"] += c
            total += c
        for d in days:
            d["meals"].sort(key=lambda x: (core.SLOT_ORDER.get(x["slot"], 9), x["id"]))
            for k in ("kcal", "protein", "carbs", "fat", "cost"):
                d[k] = round(d[k], 1)
            d["on_target"] = core.on_target(d["kcal"], d["protein"], u["kcal_goal"], u["protein_goal"]) if d["meals"] else None
        exp = self.db.rows("SELECT p.id, i.name, p.qty, i.unit, p.expires FROM pantry_items p JOIN ingredients i ON i.id = p.ingredient_id WHERE p.household_id = ? AND p.expires IS NOT NULL AND p.expires <> '' ORDER BY p.expires", [hid])
        return {"plan": p, "days": days, "cost": round(total, 2), "budget": h["weekly_budget"], "budget_state": core.budget_state(total, h["weekly_budget"]), "portions": self.portions(hid),
                "goals": {k: u[k + "_goal"] for k in ("kcal", "protein", "carbs", "fat")}, "expiring": [e for e in exp if core.expiring(e["expires"])],
                "meal_count": len(meals), "cooked": sum(1 for m in meals if m["cooked"])}

    def _editable(self, uid: int, plan_id: int) -> dict[str, Any]:
        p = self.db.row("SELECT * FROM plans WHERE id = ?", [plan_id])
        self.need(p is not None and p["household_id"] == self.hid(uid), "That is not your plan.")
        assert p is not None
        self.need(p["status"] == "draft", "This week is locked. Unlock it to change meals.", "M7")
        return p

    def add_meal(self, uid: int, plan_id: int, day: int, slot: str, recipe_id: int, servings: float = 0, override: bool = False) -> dict[str, Any]:
        p = self._editable(uid, plan_id)
        self.need(0 <= int(day) <= 6 and slot in core.SLOTS, "Pick a day and a meal slot.")
        r = self.db.row("SELECT * FROM recipes WHERE id = ? AND status = 'published'", [recipe_id])
        self.need(r is not None, "Recipe not found.")
        assert r is not None
        have = self.db.rows("SELECT slot, recipe_id FROM plan_meals WHERE plan_id = ? AND day = ?", [plan_id, day])
        self.need(len(have) < core.MAX_MEALS_PER_DAY, f"A day holds at most {core.MAX_MEALS_PER_DAY} meals.", "M6")
        self.need(sum(1 for x in have if x["slot"] == slot) < 2, "A slot holds at most 2 meals.", "M6")
        self.need(all(x["recipe_id"] != recipe_id for x in have), "That recipe is already planned that day.", "M7")
        card = self.recipe_card(r, uid)
        if card.get("conflict_allergens") and not override:
            self.need(False, "Contains " + ", ".join(card["conflict_allergens"]) + " (allergy in your household). Confirm to add anyway.", "M1")
        if card.get("conflict_diets") and not override:
            self.need(False, "Not " + ", ".join(card["conflict_diets"]) + " friendly. Confirm to add anyway.", "M2")
        s = float(servings) or self.portions(int(p["household_id"]))
        self.need(0.5 <= s <= 24, "Servings are 0.5 to 24.")
        mid = self.db.insert("plan_meals", {"plan_id": plan_id, "day": int(day), "slot": slot, "recipe_id": recipe_id, "servings": s, "cooked": 0})
        self.log(uid, "plan.add", r["title"], f"day {day} {slot}")
        return {"id": mid}

    def remove_meal(self, uid: int, meal_id: int) -> dict[str, Any]:
        m = self.db.row("SELECT * FROM plan_meals WHERE id = ?", [meal_id])
        self.need(m is not None, "Meal not found.")
        assert m is not None
        self._editable(uid, m["plan_id"])
        self.db.run("DELETE FROM plan_meals WHERE leftover_of = ?", [meal_id])
        self.db.run("DELETE FROM plan_meals WHERE id = ?", [meal_id])
        return {"ok": True}

    def set_meal_servings(self, uid: int, meal_id: int, servings: float) -> dict[str, Any]:
        m = self.db.row("SELECT * FROM plan_meals WHERE id = ?", [meal_id])
        self.need(m is not None, "Meal not found.")
        assert m is not None
        self._editable(uid, m["plan_id"])
        self.need(0.5 <= float(servings) <= 24, "Servings are 0.5 to 24.")
        self.db.update("plan_meals", meal_id, {"servings": float(servings)})
        return {"ok": True}

    def swap_meal(self, uid: int, meal_id: int, recipe_id: int, override: bool = False) -> dict[str, Any]:
        """M14: put a different recipe in a planned slot and keep the servings."""
        m = self.db.row("SELECT * FROM plan_meals WHERE id = ?", [meal_id])
        self.need(m is not None, "Meal not found.")
        assert m is not None
        self._editable(uid, m["plan_id"])
        self.need(int(recipe_id) != m["recipe_id"], "That is the recipe already in this slot.")
        r = self.db.row("SELECT * FROM recipes WHERE id = ? AND status = 'published'", [recipe_id])
        self.need(r is not None, "Recipe not found.")
        assert r is not None
        same_day = self.db.rows("SELECT recipe_id FROM plan_meals WHERE plan_id = ? AND day = ? AND id <> ?", [m["plan_id"], m["day"], meal_id])
        self.need(all(x["recipe_id"] != int(recipe_id) for x in same_day), "That recipe is already planned that day.", "M7")
        card = self.recipe_card(r, uid)
        if card.get("conflict_allergens") and not override:
            self.need(False, "Contains " + ", ".join(card["conflict_allergens"]) + " (allergy in your household). Confirm to swap anyway.", "M1")
        if card.get("conflict_diets") and not override:
            self.need(False, "Not " + ", ".join(card["conflict_diets"]) + " friendly. Confirm to swap anyway.", "M2")
        self.db.update("plan_meals", meal_id, {"recipe_id": int(recipe_id), "cooked": 0, "leftover_of": None})
        self.log(uid, "plan.swap", r["title"], f"kept {m['servings']} servings")
        return {"id": meal_id, "servings": m["servings"], "recipe": r["title"]}

    def lock_plan(self, uid: int, plan_id: int, lock: bool) -> dict[str, Any]:
        p = self.db.row("SELECT * FROM plans WHERE id = ?", [plan_id])
        self.need(p is not None and p["household_id"] == self.hid(uid), "That is not your plan.")
        self.need(not lock or self.db.value("SELECT COUNT(*) FROM plan_meals WHERE plan_id = ?", [plan_id], 0) > 0, "Plan at least one meal first.")
        self.db.update("plans", plan_id, {"status": "locked" if lock else "draft"})
        self.log(uid, "plan.lock" if lock else "plan.unlock", str(plan_id))
        return {"status": "locked" if lock else "draft"}

    def leftover(self, uid: int, meal_id: int) -> dict[str, Any]:
        """M15: copy a dinner to the next day's lunch."""
        m = self.db.row("SELECT * FROM plan_meals WHERE id = ?", [meal_id])
        self.need(m is not None, "Meal not found.")
        assert m is not None
        self._editable(uid, m["plan_id"])
        self.need(m["slot"] == "dinner" and m["day"] < 6, "Leftovers go from a dinner (Mon to Sat) to the next lunch.", "M15")
        self.need(not self.db.value("SELECT 1 FROM plan_meals WHERE leftover_of = ?", [meal_id], 0), "That dinner already has leftovers.")
        lid = self.db.insert("plan_meals", {"plan_id": m["plan_id"], "day": m["day"] + 1, "slot": "lunch", "recipe_id": m["recipe_id"], "servings": 1, "leftover_of": meal_id, "note": "Leftovers"})
        return {"id": lid}

    def autoplan(self, uid: int, plan_id: int, slots: list[str] | None = None, clear: bool = False, seed: int = 0) -> dict[str, Any]:
        """M13."""
        p = self._editable(uid, plan_id)
        hid = int(p["household_id"])
        slots = [s for s in (slots or ["breakfast", "lunch", "dinner"]) if s in core.SLOTS]
        self.need(bool(slots), "Pick at least one meal slot.")
        if clear:
            self.db.run("DELETE FROM plan_meals WHERE plan_id = ?", [plan_id])
        diets, allergies = self.household_diets(hid, uid)
        rng = random.Random(seed or plan_id)
        pool = [self.recipe_card(r, uid) for r in self.db.rows("SELECT * FROM recipes WHERE status = 'published'")]
        pool = [c for c in pool if not c.get("conflict_allergens") and not c.get("conflict_diets")]
        used = {m["recipe_id"] for m in self.db.rows("SELECT recipe_id FROM plan_meals WHERE plan_id = ?", [plan_id])}
        added = 0
        last_cuisine: dict[int, str] = {}
        for day in range(7):
            have = self.db.rows("SELECT slot FROM plan_meals WHERE plan_id = ? AND day = ?", [plan_id, day])
            for slot in slots:
                if len(have) >= core.MAX_MEALS_PER_DAY or any(x["slot"] == slot for x in have):
                    continue
                cap = core.WEEKDAY_PREP_CAP if day < 5 else 999
                cands = [c for c in pool if c["meal"] == slot and c["id"] not in used and c["total_min"] <= cap and c["cuisine"] != last_cuisine.get(day - 1 if slot == "dinner" else -9)]
                if not cands:
                    cands = [c for c in pool if c["meal"] == slot and c["id"] not in used]
                if not cands:
                    continue
                cands.sort(key=lambda c: (-(c["rating"] or 0) + rng.random() * 2.5, c["cost"]))
                pick = cands[0]
                used.add(pick["id"])
                if slot == "dinner":
                    last_cuisine[day] = pick["cuisine"]
                self.db.insert("plan_meals", {"plan_id": plan_id, "day": day, "slot": slot, "recipe_id": pick["id"], "servings": self.portions(hid), "cooked": 0})
                have.append({"slot": slot})
                added += 1
        self.log(uid, "plan.auto", str(plan_id), f"{added} meals")
        return {"added": added}

    # ------------------------------------------------------------ cooking and diary
    def cook(self, uid: int, meal_id: int) -> dict[str, Any]:
        """M16."""
        m = self.db.row("SELECT * FROM plan_meals WHERE id = ?", [meal_id])
        self.need(m is not None, "Meal not found.")
        assert m is not None
        p = self.db.row("SELECT * FROM plans WHERE id = ?", [m["plan_id"]])
        self.need(p is not None and p["household_id"] == self.hid(uid), "That is not your meal.")
        assert p is not None
        self.need(not m["cooked"], "That meal is already cooked.")
        r = self.db.row("SELECT * FROM recipes WHERE id = ?", [m["recipe_id"]])
        assert r is not None
        used = []
        if not m["leftover_of"]:
            for x in self.recipe_lines(r["id"]):
                need = core.scale(x["qty"], r["servings"], m["servings"])
                have = self.db.row("SELECT * FROM pantry_items WHERE household_id = ? AND ingredient_id = ?", [self.hid(uid), x["ingredient_id"]])
                if have:
                    take = min(float(have["qty"]), need)
                    left = round(float(have["qty"]) - take, 2)
                    if left <= 0:
                        self.db.run("DELETE FROM pantry_items WHERE id = ?", [have["id"]])
                    else:
                        self.db.update("pantry_items", have["id"], {"qty": left})
                    used.append({"name": x["name"], "qty": round(take, 1), "unit": x["unit"]})
        n = core.nutrition(self.recipe_lines(r["id"]), r["servings"])
        day = (date.fromisoformat(p["week_start"]) + timedelta(days=m["day"])).isoformat()
        self.db.insert("nutrition_log", {"user_id": uid, "day": day, "slot": m["slot"], "label": r["title"], "recipe_id": r["id"], "servings": 1, "kcal": n["kcal"], "protein": n["protein"], "carbs": n["carbs"], "fat": n["fat"]})
        self.db.update("plan_meals", meal_id, {"cooked": 1})
        self.log(uid, "meal.cooked", r["title"])
        return {"used": used, "nutrition": n}

    def log_food(self, uid: int, day: str, slot: str, label: str, kcal: float, protein: float = 0, carbs: float = 0, fat: float = 0) -> dict[str, Any]:
        self.need(label.strip() != "" and 0 < float(kcal) <= 3000, "Give a name and calories (1 to 3000).")
        self.need(slot in core.SLOTS, "Choose a meal slot.")
        self.db.insert("nutrition_log", {"user_id": uid, "day": day or core.today().isoformat(), "slot": slot, "label": label.strip()[:80], "servings": 1, "kcal": float(kcal), "protein": float(protein), "carbs": float(carbs), "fat": float(fat)})
        return {"ok": True}

    def delete_log(self, uid: int, log_id: int) -> dict[str, Any]:
        self.need(self.db.value("SELECT 1 FROM nutrition_log WHERE id = ? AND user_id = ?", [log_id, uid], 0), "That entry is not yours.")
        self.db.run("DELETE FROM nutrition_log WHERE id = ?", [log_id])
        return {"ok": True}

    def set_water(self, uid: int, day: str, glasses: int) -> dict[str, Any]:
        self.need(0 <= int(glasses) <= 20, "Water is 0 to 20 glasses.", "M19")
        self.db.run("INSERT INTO water_log(user_id, day, glasses) VALUES (?,?,?) ON CONFLICT(user_id, day) DO UPDATE SET glasses = excluded.glasses", [uid, day or core.today().isoformat(), int(glasses)])
        return {"glasses": int(glasses)}

    def diary(self, uid: int, day: str = "") -> dict[str, Any]:
        day = day or core.today().isoformat()
        u = self.user(uid)
        rows = self.db.rows("SELECT * FROM nutrition_log WHERE user_id = ? AND day = ? ORDER BY id", [uid, day])
        tot = {k: round(sum(r[k] for r in rows), 1) for k in ("kcal", "protein", "carbs", "fat")}
        week = []
        for i in range(6, -1, -1):
            d = (date.fromisoformat(day) - timedelta(days=i)).isoformat()
            week.append({"day": d, "kcal": round(float(self.db.value("SELECT COALESCE(SUM(kcal),0) FROM nutrition_log WHERE user_id = ? AND day = ?", [uid, d], 0)), 0),
                         "protein": round(float(self.db.value("SELECT COALESCE(SUM(protein),0) FROM nutrition_log WHERE user_id = ? AND day = ?", [uid, d], 0)), 0)})
        return {"day": day, "rows": rows, "total": tot, "goals": {k: u[k + "_goal"] for k in ("kcal", "protein", "carbs", "fat")}, "water": int(self.db.value("SELECT glasses FROM water_log WHERE user_id = ? AND day = ?", [uid, day], 0)),
                "water_goal": u["water_goal"], "week": week, "on_target": core.on_target(tot["kcal"], tot["protein"], u["kcal_goal"], u["protein_goal"]) if rows else None}

    def save_goals(self, uid: int, data: dict[str, Any]) -> dict[str, Any]:
        vals = {}
        for k, lo, hi in (("kcal_goal", 1000, 5000), ("protein_goal", 20, 300), ("carbs_goal", 20, 600), ("fat_goal", 10, 250), ("water_goal", 1, 20)):
            if k in data:
                v = int(data[k])
                self.need(lo <= v <= hi, f"{k.split('_')[0].capitalize()} must be {lo} to {hi}.")
                vals[k] = v
        if "diet" in data:
            self.need(data["diet"] in core.DIETS, "Unknown diet.")
            vals["diet"] = data["diet"]
        if "allergies" in data:
            a = core.split(str(data["allergies"]))
            self.need(a <= set(core.ALLERGENS), "Unknown allergen. Use: " + ", ".join(core.ALLERGENS) + ".")
            vals["allergies"] = ", ".join(sorted(a))
        self.db.update("users", uid, vals)
        return self.user(uid)
