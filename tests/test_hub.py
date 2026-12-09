"""Business rule tests of PlateWise (M1-M20). Run: python -m unittest discover -s tests -v"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed import seed  # noqa: E402
from logic import core  # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import PlateWiseHub  # noqa: E402

ADMIN, EDITOR = 1, 2


class HubTest(unittest.TestCase):
    path: str
    hub: PlateWiseHub

    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(tempfile.mkdtemp(), "t.db")
        seed(cls.path)
        cls.hub = PlateWiseHub(Database(cls.path))
        cls.hub.db.connect()
        cls.cook = int(cls.hub.db.value("SELECT id FROM users WHERE role = 'cook' ORDER BY id LIMIT 1"))

    def fresh_cook(self, diet: str = "any", allergies: str = "") -> int:
        hub = self.hub
        hid = hub.db.insert("households", {"name": "T", "weekly_budget": 100})
        return hub.db.insert("users", {"name": "Test Cook", "email": f"t{hid}@t.test", "role": "cook", "household_id": hid, "diet": diet, "allergies": allergies, "created": core.stamp()})

    def recipe_with(self, allergen: str = "", none_of: str = "") -> int:
        rows = self.hub.db.rows("SELECT r.id FROM recipes r WHERE r.status = 'published'")
        for r in rows:
            lines = self.hub.recipe_lines(r["id"])
            al = set().union(*[core.split(x["allergen"]) for x in lines])
            if (allergen and allergen in al) or (none_of and none_of not in al and not al):
                return r["id"]
        raise AssertionError("no recipe")

    def raises(self, rule: str | None, fn, *a, **k):
        with self.assertRaises(ValidationError) as ctx:
            fn(*a, **k)
        if rule:
            self.assertEqual(ctx.exception.rule, rule)

    def test_seed_volume(self):
        db = self.hub.db
        self.assertGreaterEqual(db.value("SELECT COUNT(*) FROM recipes WHERE status = 'published'"), 85)
        self.assertGreaterEqual(db.value("SELECT COUNT(*) FROM ingredients"), 90)
        self.assertGreaterEqual(db.value("SELECT COUNT(*) FROM plan_meals"), 1000)

    def test_m1_allergen_blocks_planning_unless_override(self):
        u = self.fresh_cook(allergies="dairy")
        pid = self.hub.plan(u)["plan"]["id"]
        rid = self.recipe_with("dairy")
        self.raises("M1", self.hub.add_meal, u, pid, 0, "dinner", rid)
        self.assertTrue(self.hub.add_meal(u, pid, 0, "dinner", rid, override=True)["id"])

    def test_m2_diet_blocks(self):
        u = self.fresh_cook(diet="vegan")
        pid = self.hub.plan(u)["plan"]["id"]
        meat = self.hub.db.value("SELECT r.id FROM recipes r JOIN recipe_ingredients ri ON ri.recipe_id = r.id JOIN ingredients i ON i.id = ri.ingredient_id WHERE i.name = 'Chicken breast' AND r.status = 'published' LIMIT 1")
        self.raises("M2", self.hub.add_meal, u, pid, 0, "dinner", meat)

    def test_m3_scaling_and_m4_nutrition(self):
        self.assertEqual(core.scale(200, 4, 2), 100)
        n = core.nutrition([{"qty": 100, "kcal": 2, "protein": 0.1, "carbs": 0.3, "fat": 0.05, "fiber": 0}], 2)
        self.assertEqual(n["kcal"], 100.0)

    def test_m5_cost_uses_cheapest_store(self):
        r = self.hub.recipes(self.cook)[0]
        base = core.cost([dict(x, price=x["price"]) for x in self.hub.recipe_lines(r["id"])], r["servings"])
        self.assertLessEqual(r["cost"], base * 1.01)

    def test_m6_slot_and_day_limits(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        ids = [r["id"] for r in self.hub.recipes(u, meal="snack")][:4] + [r["id"] for r in self.hub.recipes(u, meal="lunch")][:4]
        ok = 0
        for rid in ids:
            c = self.hub.recipe_card(self.hub.db.row("SELECT * FROM recipes WHERE id = ?", [rid]) or {}, u)
            if c["meal"] == "snack" and ok < 2:
                self.hub.add_meal(u, pid, 0, "snack", rid, override=True)
                ok += 1
        extra = [r["id"] for r in self.hub.recipes(u, meal="snack")][2]
        self.raises("M6", self.hub.add_meal, u, pid, 0, "snack", extra, 0, True)

    def test_m7_same_recipe_same_day_and_locked_plan(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        rid = self.hub.recipes(u, meal="dinner")[0]["id"]
        self.hub.add_meal(u, pid, 1, "dinner", rid, override=True)
        self.raises("M7", self.hub.add_meal, u, pid, 1, "dinner", rid, 0, True)
        self.hub.lock_plan(u, pid, True)
        self.raises("M7", self.hub.add_meal, u, pid, 2, "dinner", rid, 0, True)

    def test_m8_m9_grocery_merges_and_subtracts_pantry(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        a, b = [r["id"] for r in self.hub.recipes(u, meal="dinner") if "Pasta" in [x["name"] for x in self.hub.recipe_lines(r["id"])]][:2]
        self.hub.add_meal(u, pid, 0, "dinner", a, 2, True)
        self.hub.add_meal(u, pid, 1, "dinner", b, 2, True)
        pasta = int(self.hub.db.value("SELECT id FROM ingredients WHERE name = 'Pasta'"))
        g1 = self.hub.build_list(u, pid)
        line = next(i for a_ in g1["aisles"] for i in a_["items"] if i["ingredient_id"] == pasta)
        self.assertEqual(sum(1 for a_ in g1["aisles"] for i in a_["items"] if i["ingredient_id"] == pasta), 1)
        self.hub.pantry_set(u, pasta, 100000)
        g2 = self.hub.build_list(u, pid)
        line2 = next(i for a_ in g2["aisles"] for i in a_["items"] if i["ingredient_id"] == pasta)
        self.assertEqual(line2["qty"], 0)
        self.assertGreater(line["qty"], 0)

    def test_m10_aisle_order(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        self.hub.autoplan(u, pid)
        g = self.hub.build_list(u, pid)
        order = [a["aisle"] for a in g["aisles"]]
        self.assertEqual(order, sorted(order, key=lambda a: core.AISLES.index(a)))

    def test_m11_budget_states(self):
        self.assertEqual(core.budget_state(50, 100), "ok")
        self.assertEqual(core.budget_state(91, 100), "warning")
        self.assertEqual(core.budget_state(100, 100), "over")

    def test_m12_expiry(self):
        self.assertTrue(core.expiring((core.today() + timedelta(days=2)).isoformat()))
        self.assertFalse(core.expiring((core.today() + timedelta(days=9)).isoformat()))

    def test_m13_autoplan_no_repeats_and_respects_allergy(self):
        u = self.fresh_cook(allergies="nuts")
        pid = self.hub.plan(u)["plan"]["id"]
        self.assertGreater(self.hub.autoplan(u, pid)["added"], 10)
        ids = [m["recipe_id"] for m in self.hub.db.rows("SELECT recipe_id FROM plan_meals WHERE plan_id = ?", [pid])]
        self.assertEqual(len(ids), len(set(ids)))
        for m in self.hub.db.rows("SELECT recipe_id FROM plan_meals WHERE plan_id = ?", [pid]):
            self.assertFalse(self.hub.recipe_card(self.hub.db.row("SELECT * FROM recipes WHERE id = ?", [m["recipe_id"]]) or {}, u).get("conflict_allergens"))

    def test_m14_on_target(self):
        self.assertTrue(core.on_target(2000, 100, 2000, 100))
        self.assertFalse(core.on_target(1500, 100, 2000, 100))
        self.assertFalse(core.on_target(2000, 50, 2000, 100))

    def test_m15_leftovers(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        rid = self.hub.recipes(u, meal="dinner")[0]["id"]
        mid = self.hub.add_meal(u, pid, 2, "dinner", rid, override=True)["id"]
        self.hub.leftover(u, mid)
        self.raises(None, self.hub.leftover, u, mid)
        lunch = self.hub.db.row("SELECT * FROM plan_meals WHERE leftover_of = ?", [mid])
        self.assertEqual((lunch or {}).get("day"), 3)
        sun = self.hub.add_meal(u, pid, 6, "dinner", self.hub.recipes(u, meal="dinner")[1]["id"], override=True)["id"]
        self.raises("M15", self.hub.leftover, u, sun)

    def test_m16_cooking_uses_pantry_and_logs(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        rid = self.hub.recipes(u, meal="dinner")[0]["id"]
        mid = self.hub.add_meal(u, pid, 0, "dinner", rid, 2, True)["id"]
        first = self.hub.recipe_lines(rid)[0]
        self.hub.pantry_set(u, first["ingredient_id"], 5000)
        before = self.hub.db.value("SELECT qty FROM pantry_items WHERE household_id = ? AND ingredient_id = ?", [self.hub.hid(u), first["ingredient_id"]])
        self.hub.cook(u, mid)
        after = self.hub.db.value("SELECT qty FROM pantry_items WHERE household_id = ? AND ingredient_id = ?", [self.hub.hid(u), first["ingredient_id"]])
        self.assertLess(after, before)
        self.assertEqual(self.hub.db.value("SELECT COUNT(*) FROM nutrition_log WHERE user_id = ? AND recipe_id = ?", [u, rid]), 1)
        self.raises(None, self.hub.cook, u, mid)

    def test_m17_rating_needs_cooking(self):
        u = self.fresh_cook()
        rid = self.hub.recipes(u)[0]["id"]
        self.raises("M17", self.hub.rate, u, rid, 5)
        pid = self.hub.plan(u)["plan"]["id"]
        mid = self.hub.add_meal(u, pid, 0, "dinner", self.hub.recipes(u, meal="dinner")[0]["id"], 2, True)["id"]
        self.hub.cook(u, mid)
        r2 = self.hub.db.value("SELECT recipe_id FROM plan_meals WHERE id = ?", [mid])
        self.hub.rate(u, r2, 4, "Nice")
        self.hub.rate(u, r2, 5, "Better")
        self.assertEqual(self.hub.db.value("SELECT COUNT(*) FROM ratings WHERE user_id = ? AND recipe_id = ?", [u, r2]), 1)

    def test_m18_recipe_publication(self):
        self.assertIsNotNone(core.valid_recipe("Ab", 3, 3))
        self.assertIsNotNone(core.valid_recipe("Good title", 1, 3))
        self.assertIsNone(core.valid_recipe("Good title", 2, 2))
        ing = [{"ingredient_id": 1, "qty": 100}, {"ingredient_id": 2, "qty": 50}]
        self.raises("M18", self.hub.save_recipe, EDITOR, {"title": "Quick test dish", "meal": "lunch", "servings": 2, "ingredients": ing, "steps": [{"text": "Only one"}], "submit": True})
        out = self.hub.save_recipe(EDITOR, {"title": "Quick test dish", "meal": "lunch", "servings": 2, "ingredients": ing, "steps": [{"text": "Chop."}, {"text": "Cook."}], "submit": True})
        self.assertEqual(out["status"], "pending")
        self.raises(None, self.hub.set_recipe_status, EDITOR, out["id"], "published")
        self.hub.set_recipe_status(ADMIN, out["id"], "published")
        self.assertEqual(self.hub.db.value("SELECT status FROM recipes WHERE id = ?", [out["id"]]), "published")

    def test_m19_water(self):
        u = self.fresh_cook()
        self.raises("M19", self.hub.set_water, u, "", 25)
        self.assertEqual(self.hub.set_water(u, "", 6)["glasses"], 6)

    def test_m20_household_limits(self):
        u = self.fresh_cook()
        self.raises("M20", self.hub.save_member, u, {"name": "Kid", "portion": 3})
        for i in range(8):
            self.hub.save_member(u, {"name": f"Member {i}", "portion": 1})
        self.raises("M20", self.hub.save_member, u, {"name": "Ninth", "portion": 1})
        self.assertEqual(self.hub.portions(self.hub.hid(u)), 9.0)

    def test_roles_and_isolation(self):
        self.raises(None, self.hub.save_recipe, self.cook, {"title": "Nope nope", "meal": "lunch", "servings": 2})
        self.raises(None, self.hub.set_user, EDITOR, self.cook, "active", 0)
        other = self.fresh_cook()
        pid = self.hub.plan(self.cook)["plan"]["id"]
        self.raises(None, self.hub.add_meal, other, pid, 0, "dinner", 1)

    def test_store_comparison_and_finish_shopping(self):
        u = self.fresh_cook()
        pid = self.hub.plan(u)["plan"]["id"]
        self.hub.autoplan(u, pid)
        g = self.hub.build_list(u, pid)
        cmp_ = self.hub.compare_stores(u, g["list"]["id"])
        self.assertEqual(len(cmp_), 4)
        self.assertTrue(cmp_[0]["best"])
        for a in g["aisles"]:
            for i in a["items"]:
                self.hub.check_item(u, i["id"], True)
        self.assertGreater(self.hub.finish_shopping(u, g["list"]["id"])["moved"], 3)
        self.assertGreater(len(self.hub.pantry(u)["items"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)

    def test_swap_keeps_the_servings(self):
        hub = self.hub
        uid = self.fresh_cook()
        p = hub.plan(uid)
        pid = int(p["plan"]["id"])
        rid = int(hub.db.value("SELECT id FROM recipes WHERE status = 'published' AND meal = 'dinner' LIMIT 1"))
        mid = int(hub.add_meal(uid, pid, 0, "dinner", rid, servings=4)["id"])
        other = int(hub.db.value("SELECT id FROM recipes WHERE status = 'published' AND meal = 'dinner' AND id <> ? LIMIT 1", [rid]))
        out = hub.swap_meal(uid, mid, other, override=True)
        self.assertEqual(out["servings"], 4)
        row = hub.db.row("SELECT recipe_id, servings FROM plan_meals WHERE id = ?", [mid])
        self.assertEqual(int(row["recipe_id"]), other)
        self.assertEqual(row["servings"], 4)
        with self.assertRaises(ValidationError):
            hub.swap_meal(uid, mid, other, override=True)
