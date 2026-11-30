"""Pure business rules of PlateWise (no database here, so they are easy to test).

Rules M1-M20 live next to the code that enforces them:
  M1  a recipe that contains an allergen of the cook or of a household member cannot be planned or cooked without an explicit override
  M2  a diet (vegetarian, vegan, pescatarian, gluten free, dairy free, keto) hides every recipe with a blocked ingredient
  M3  servings scale every ingredient in proportion; the plan uses the household portion sum
  M4  nutrition per serving is the sum of ingredient nutrition divided by the recipe servings
  M5  cost per serving is the sum of ingredient prices (cheapest store) divided by servings
  M6  one day holds at most 5 meals and one slot (breakfast, lunch, dinner, snack) holds at most 2
  M7  the same recipe cannot be planned twice on one day, and a locked plan cannot be edited
  M8  the grocery list adds the same ingredient from all meals into one line and rounds the amount up to a buyable pack
  M9  the pantry is subtracted from the list before shopping; what is covered shows as "in pantry"
  M10 the list is grouped by store aisle in walking order
  M11 the weekly cost is compared with the household budget: warning at 90 %, over at 100 %
  M12 a pantry item that expires within 3 days is flagged and the planner suggests recipes that use it
  M13 auto-plan fills empty slots with no recipe repeated within the plan, cuisines varied and prep time below the weekday cap (45 min Mon-Fri)
  M14 a day is on target when calories are within 10 % of the goal and protein is at least 90 % of its goal
  M15 a leftover meal copies a cooked dinner to the next day's lunch at no extra shopping
  M16 cooking a meal removes its ingredients from the pantry (never below zero) and logs the nutrition
  M17 a rating needs a recipe the cook has cooked; one rating per cook and recipe
  M18 a recipe becomes published only with at least 2 ingredients, 2 steps and a title of 4 characters; editors send it to review, admins publish
  M19 water goal counts glasses per day, 0 to 20
  M20 a household has at most 8 members and every member portion is 0.5 to 2.0
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

SLOTS = ["breakfast", "lunch", "dinner", "snack"]
SLOT_ORDER = {s: i for i, s in enumerate(SLOTS)}
DIETS = ["any", "vegetarian", "vegan", "pescatarian", "gluten free", "dairy free", "keto"]
ALLERGENS = ["gluten", "dairy", "egg", "nuts", "peanut", "soy", "fish", "shellfish", "sesame"]
AISLES = ["Produce", "Bakery", "Meat and fish", "Dairy and eggs", "Pantry", "Frozen", "Spices", "Drinks"]
AISLE_COLORS = {"Produce": "#5EBD21", "Bakery": "#B56800", "Meat and fish": "#D10505", "Dairy and eggs": "#4FA8A0", "Pantry": "#E16120", "Frozen": "#2D8FDD", "Spices": "#8E5BD6", "Drinks": "#3A9691"}
# diet -> ingredient diet_block tags that it forbids
DIET_BLOCKS = {"any": set(), "vegetarian": {"meat", "fish"}, "vegan": {"meat", "fish", "dairy", "egg", "honey"}, "pescatarian": {"meat"},
               "gluten free": {"gluten"}, "dairy free": {"dairy"}, "keto": {"carb"}}
WEEKDAY_PREP_CAP = 45
MAX_MEALS_PER_DAY = 5
MAX_MEMBERS = 8


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def stamp(dt: datetime | None = None) -> str:
    return (dt or now()).strftime("%Y-%m-%d %H:%M")


def today() -> date:
    return date.today()


def week_start(d: date | None = None) -> date:
    d = d or today()
    return d - timedelta(days=d.weekday())


def split(text: str) -> set[str]:
    return {x.strip().lower() for x in str(text or "").replace(";", ",").split(",") if x.strip()}


def blocked_by_diet(diet: str, tags: set[str]) -> bool:
    """M2."""
    return bool(DIET_BLOCKS.get(diet, set()) & tags)


def allergen_hits(allergies: set[str], recipe_allergens: set[str]) -> set[str]:
    """M1."""
    return allergies & recipe_allergens


def nutrition(items: list[dict], servings: int) -> dict[str, float]:
    """M4: items carry qty and per-unit kcal, protein, carbs, fat, fiber."""
    tot = {"kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0}
    for i in items:
        for k in tot:
            tot[k] += float(i["qty"]) * float(i[k])
    s = max(1, servings)
    return {k: round(v / s, 1) for k, v in tot.items()}


def cost(items: list[dict], servings: int) -> float:
    """M5."""
    return round(sum(float(i["qty"]) * float(i["price"]) for i in items) / max(1, servings), 2)


def scale(qty: float, recipe_servings: int, wanted: float) -> float:
    """M3."""
    return qty * wanted / max(1, recipe_servings)


def pack(qty: float, unit: str) -> float:
    """M8: round the amount up to a buyable step."""
    step = {"g": 50, "ml": 100, "pc": 1, "tbsp": 1, "tsp": 1, "cup": 0.5}.get(unit, 1)
    return math.ceil(round(qty / step, 6)) * step


def budget_state(spent: float, budget: float) -> str:
    """M11."""
    if budget <= 0:
        return "ok"
    r = spent / budget
    return "over" if r >= 1 else "warning" if r >= 0.9 else "ok"


def expiring(expires: str | None, ref: date | None = None) -> bool:
    """M12."""
    if not expires:
        return False
    try:
        return (date.fromisoformat(expires) - (ref or today())).days <= 3
    except ValueError:
        return False


def on_target(kcal: float, protein: float, kcal_goal: int, protein_goal: int) -> bool:
    """M14."""
    return abs(kcal - kcal_goal) <= 0.1 * kcal_goal and protein >= 0.9 * protein_goal


def valid_recipe(title: str, ingredients: int, steps: int) -> str | None:
    """M18: returns the reason when the recipe cannot be published."""
    if len(title.strip()) < 4:
        return "A recipe title has at least 4 characters."
    if ingredients < 2:
        return "A recipe needs at least 2 ingredients."
    if steps < 2:
        return "A recipe needs at least 2 steps."
    return None


def fmt_qty(qty: float, unit: str) -> str:
    if unit == "g" and qty >= 1000:
        return f"{qty / 1000:.2f}".rstrip("0").rstrip(".") + " kg"
    if unit == "ml" and qty >= 1000:
        return f"{qty / 1000:.2f}".rstrip("0").rstrip(".") + " l"
    n = f"{qty:.1f}".rstrip("0").rstrip(".") if qty != int(qty) else str(int(qty))
    return f"{n} {unit}"
