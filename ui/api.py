"""JSON routes of the PlateWise web app. The signed-in person is passed as ?u=ID."""

from __future__ import annotations

from typing import Any, Callable

from logic.hub import PlateWiseHub

Route = Callable[[dict, dict], Any]


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def build_routes(hub: PlateWiseHub) -> dict[str, Route]:
    def me(q: dict, b: dict) -> int:
        return _int(q.get("u", b.get("u")), 0)

    def editor(fn: Route) -> Route:
        def inner(q: dict, b: dict) -> Any:
            hub.need(hub.is_editor(me(q, b)), "Only editors and admins can open this.")
            return fn(q, b)
        return inner

    def admin(fn: Route) -> Route:
        def inner(q: dict, b: dict) -> Any:
            hub.need(hub.is_admin(me(q, b)), "Only admins can open this.")
            return fn(q, b)
        return inner

    def val(q: dict, b: dict, key: str, default: Any = "") -> Any:
        return q.get(key, b.get(key, default))

    def signin(q: dict, b: dict) -> Any:

        """The demo account the listing hands out. Nothing changes here."""

        hub.need(str(b.get("user", "")).strip().lower() == "demo" and str(b.get("pass", "")) == "demo1234",

                 "Wrong username or password.")

        return {"ok": True}


    routes: dict[str, Route] = {
        "/api/who": lambda q, b: hub.who(),

        "/api/signin": signin,
        "/api/lookups": lambda q, b: hub.lookups(),
        "/api/search": lambda q, b: hub.search(me(q, b), q.get("q", "")),
        "/api/home": lambda q, b: hub.home(me(q, b)),
        # recipes
        "/api/recipes": lambda q, b: hub.recipes(me(q, b), q.get("q", ""), q.get("meal", ""), q.get("cuisine", ""), q.get("tag", ""), q.get("diet", ""), _int(q.get("max_min")), q.get("sort", "popular"), q.get("fav") == "1"),
        "/api/recipe": lambda q, b: hub.recipe(me(q, b), _int(q.get("id")), _f(q.get("servings"))),
        "/api/favorite": lambda q, b: hub.toggle_favorite(me(q, b), _int(b.get("id"))),
        "/api/rate": lambda q, b: hub.rate(me(q, b), _int(b.get("id")), _int(b.get("stars")), str(b.get("comment", ""))),
        "/api/collections": lambda q, b: hub.collections(me(q, b)),
        "/api/collection/add": lambda q, b: hub.add_collection(me(q, b), str(b.get("name", "")), str(b.get("color", ""))),
        "/api/collection/recipe": lambda q, b: hub.collect(me(q, b), _int(b.get("id")), _int(b.get("recipe")), bool(b.get("add", True))),
        # planning
        "/api/plan": lambda q, b: hub.plan(me(q, b), q.get("week", "")),
        "/api/plan/add": lambda q, b: hub.add_meal(me(q, b), _int(b.get("plan")), _int(b.get("day")), str(b.get("slot", "")), _int(b.get("recipe")), _f(b.get("servings")), bool(b.get("override"))),
        "/api/plan/remove": lambda q, b: hub.remove_meal(me(q, b), _int(b.get("id"))),
        "/api/plan/servings": lambda q, b: hub.set_meal_servings(me(q, b), _int(b.get("id")), _f(b.get("servings"))),
        "/api/plan/swap": lambda q, b: hub.swap_meal(me(q, b), _int(b.get("id")), _int(b.get("recipe")), bool(b.get("override"))),
        "/api/plan/lock": lambda q, b: hub.lock_plan(me(q, b), _int(b.get("plan")), bool(b.get("lock"))),
        "/api/plan/leftover": lambda q, b: hub.leftover(me(q, b), _int(b.get("id"))),
        "/api/plan/auto": lambda q, b: hub.autoplan(me(q, b), _int(b.get("plan")), list(b.get("slots") or []), bool(b.get("clear")), _int(b.get("seed"))),
        "/api/cook": lambda q, b: hub.cook(me(q, b), _int(b.get("id"))),
        # diary
        "/api/diary": lambda q, b: hub.diary(me(q, b), q.get("day", "")),
        "/api/diary/add": lambda q, b: hub.log_food(me(q, b), str(b.get("day", "")), str(b.get("slot", "snack")), str(b.get("label", "")), _f(b.get("kcal")), _f(b.get("protein")), _f(b.get("carbs")), _f(b.get("fat"))),
        "/api/diary/delete": lambda q, b: hub.delete_log(me(q, b), _int(b.get("id"))),
        "/api/water": lambda q, b: hub.set_water(me(q, b), str(b.get("day", "")), _int(b.get("glasses"))),
        "/api/goals": lambda q, b: hub.save_goals(me(q, b), b),
        # grocery and pantry
        "/api/grocery": lambda q, b: hub.grocery(me(q, b), _int(q.get("id")), _int(q.get("store"))),
        "/api/grocery/lists": lambda q, b: hub.lists(me(q, b)),
        "/api/grocery/build": lambda q, b: hub.build_list(me(q, b), _int(b.get("plan")), b.get("pantry", True) is not False),
        "/api/grocery/check": lambda q, b: hub.check_item(me(q, b), _int(b.get("id")), bool(b.get("checked"))),
        "/api/grocery/add": lambda q, b: hub.add_item(me(q, b), _int(b.get("list")), _int(b.get("ingredient")), _f(b.get("qty"))),
        "/api/grocery/remove": lambda q, b: hub.remove_item(me(q, b), _int(b.get("id"))),
        "/api/grocery/compare": lambda q, b: hub.compare_stores(me(q, b), _int(q.get("id"))),
        "/api/grocery/store": lambda q, b: hub.set_store(me(q, b), _int(b.get("list")), _int(b.get("store"))),
        "/api/grocery/finish": lambda q, b: hub.finish_shopping(me(q, b), _int(b.get("list"))),
        "/api/pantry": lambda q, b: hub.pantry(me(q, b)),
        "/api/pantry/set": lambda q, b: hub.pantry_set(me(q, b), _int(b.get("ingredient")), _f(b.get("qty")), str(b.get("expires", ""))),
        "/api/ingredients": lambda q, b: hub.ingredients(q.get("q", "")),
        # household
        "/api/household": lambda q, b: hub.household_view(me(q, b)),
        "/api/member/save": lambda q, b: hub.save_member(me(q, b), b),
        "/api/member/remove": lambda q, b: hub.remove_member(me(q, b), _int(b.get("id"))),
        "/api/budget": lambda q, b: hub.save_budget(me(q, b), _f(b.get("budget"))),
        "/api/notifications": lambda q, b: hub.notifications(me(q, b)),
        "/api/notifications/read": lambda q, b: hub.read_notifications(me(q, b)),
        # editors and admins
        "/api/mine": editor(lambda q, b: hub.my_recipes(me(q, b))),
        "/api/recipe/save": lambda q, b: hub.save_recipe(me(q, b), b),
        "/api/review": editor(lambda q, b: hub.review_queue()),
        "/api/recipe/status": lambda q, b: hub.set_recipe_status(me(q, b), _int(b.get("id")), str(b.get("status", ""))),
        "/api/ingredient/save": lambda q, b: hub.save_ingredient(me(q, b), b),
        "/api/dashboard": admin(lambda q, b: hub.dashboard()),
        "/api/reports": admin(lambda q, b: hub.reports()),
        "/api/people": admin(lambda q, b: hub.people(q.get("q", ""))),
        "/api/user/set": lambda q, b: hub.set_user(me(q, b), _int(b.get("id")), str(b.get("field", "")), b.get("value")),
        "/api/store/price": lambda q, b: hub.save_store_price(me(q, b), _int(b.get("store")), _int(b.get("ingredient")), _f(b.get("price"))),
        "/api/activity": admin(lambda q, b: hub.activity()),
        "/api/settings/save": lambda q, b: hub.save_settings(me(q, b), b),
    }
    return routes
