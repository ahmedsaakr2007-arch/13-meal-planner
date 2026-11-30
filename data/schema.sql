PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS activity_log; DROP TABLE IF EXISTS notifications; DROP TABLE IF EXISTS collection_recipes; DROP TABLE IF EXISTS collections;
DROP TABLE IF EXISTS water_log; DROP TABLE IF EXISTS nutrition_log; DROP TABLE IF EXISTS ratings; DROP TABLE IF EXISTS favorites;
DROP TABLE IF EXISTS store_prices; DROP TABLE IF EXISTS stores; DROP TABLE IF EXISTS pantry_items; DROP TABLE IF EXISTS grocery_items; DROP TABLE IF EXISTS grocery_lists;
DROP TABLE IF EXISTS plan_meals; DROP TABLE IF EXISTS plans; DROP TABLE IF EXISTS recipe_tags; DROP TABLE IF EXISTS recipe_steps; DROP TABLE IF EXISTS recipe_ingredients;
DROP TABLE IF EXISTS recipes; DROP TABLE IF EXISTS ingredients; DROP TABLE IF EXISTS members; DROP TABLE IF EXISTS households; DROP TABLE IF EXISTS users; DROP TABLE IF EXISTS settings;

CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE households (id INTEGER PRIMARY KEY, name TEXT NOT NULL, weekly_budget REAL NOT NULL DEFAULT 120, currency TEXT NOT NULL DEFAULT '$');
CREATE TABLE users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('cook','editor','admin')),
  household_id INTEGER REFERENCES households(id), diet TEXT NOT NULL DEFAULT 'any', allergies TEXT NOT NULL DEFAULT '',
  kcal_goal INTEGER NOT NULL DEFAULT 2000, protein_goal INTEGER NOT NULL DEFAULT 100, carbs_goal INTEGER NOT NULL DEFAULT 250, fat_goal INTEGER NOT NULL DEFAULT 70,
  water_goal INTEGER NOT NULL DEFAULT 8, active INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL
);
CREATE TABLE members (id INTEGER PRIMARY KEY, household_id INTEGER NOT NULL REFERENCES households(id), name TEXT NOT NULL, diet TEXT NOT NULL DEFAULT 'any', allergies TEXT NOT NULL DEFAULT '', portion REAL NOT NULL DEFAULT 1.0);
CREATE TABLE ingredients (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, aisle TEXT NOT NULL, unit TEXT NOT NULL, kcal REAL NOT NULL, protein REAL NOT NULL, carbs REAL NOT NULL, fat REAL NOT NULL, fiber REAL NOT NULL DEFAULT 0,
  price REAL NOT NULL, allergen TEXT NOT NULL DEFAULT '', diet_block TEXT NOT NULL DEFAULT '', shelf_days INTEGER NOT NULL DEFAULT 7
);
CREATE TABLE recipes (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, cuisine TEXT NOT NULL, meal TEXT NOT NULL CHECK (meal IN ('breakfast','lunch','dinner','snack')),
  servings INTEGER NOT NULL, prep_min INTEGER NOT NULL, cook_min INTEGER NOT NULL, difficulty TEXT NOT NULL, author_id INTEGER REFERENCES users(id),
  status TEXT NOT NULL DEFAULT 'published' CHECK (status IN ('draft','pending','published','hidden')), description TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, views INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE recipe_ingredients (id INTEGER PRIMARY KEY, recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, ingredient_id INTEGER NOT NULL REFERENCES ingredients(id), qty REAL NOT NULL, note TEXT NOT NULL DEFAULT '');
CREATE TABLE recipe_steps (id INTEGER PRIMARY KEY, recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, pos INTEGER NOT NULL, text TEXT NOT NULL, timer_min INTEGER NOT NULL DEFAULT 0);
CREATE TABLE recipe_tags (recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, tag TEXT NOT NULL, PRIMARY KEY (recipe_id, tag));
CREATE TABLE plans (id INTEGER PRIMARY KEY, household_id INTEGER NOT NULL REFERENCES households(id), week_start TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','locked')), created_by INTEGER REFERENCES users(id), UNIQUE (household_id, week_start));
CREATE TABLE plan_meals (
  id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE, day INTEGER NOT NULL CHECK (day BETWEEN 0 AND 6), slot TEXT NOT NULL,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id), servings REAL NOT NULL, cooked INTEGER NOT NULL DEFAULT 0, leftover_of INTEGER REFERENCES plan_meals(id), note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE grocery_lists (id INTEGER PRIMARY KEY, household_id INTEGER NOT NULL REFERENCES households(id), plan_id INTEGER REFERENCES plans(id), name TEXT NOT NULL, store_id INTEGER, status TEXT NOT NULL DEFAULT 'open', created TEXT NOT NULL);
CREATE TABLE grocery_items (id INTEGER PRIMARY KEY, list_id INTEGER NOT NULL REFERENCES grocery_lists(id) ON DELETE CASCADE, ingredient_id INTEGER NOT NULL REFERENCES ingredients(id), qty REAL NOT NULL, checked INTEGER NOT NULL DEFAULT 0, from_pantry REAL NOT NULL DEFAULT 0, manual INTEGER NOT NULL DEFAULT 0);
CREATE TABLE pantry_items (id INTEGER PRIMARY KEY, household_id INTEGER NOT NULL REFERENCES households(id), ingredient_id INTEGER NOT NULL REFERENCES ingredients(id), qty REAL NOT NULL, bought TEXT NOT NULL, expires TEXT, UNIQUE (household_id, ingredient_id));
CREATE TABLE stores (id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, factor REAL NOT NULL DEFAULT 1.0, color TEXT NOT NULL DEFAULT '#5EBD21');
CREATE TABLE store_prices (store_id INTEGER NOT NULL REFERENCES stores(id), ingredient_id INTEGER NOT NULL REFERENCES ingredients(id), price REAL NOT NULL, PRIMARY KEY (store_id, ingredient_id));
CREATE TABLE favorites (user_id INTEGER NOT NULL REFERENCES users(id), recipe_id INTEGER NOT NULL REFERENCES recipes(id), added TEXT NOT NULL, PRIMARY KEY (user_id, recipe_id));
CREATE TABLE ratings (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), recipe_id INTEGER NOT NULL REFERENCES recipes(id), stars INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5), comment TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, UNIQUE (user_id, recipe_id));
CREATE TABLE nutrition_log (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), day TEXT NOT NULL, slot TEXT NOT NULL, label TEXT NOT NULL, recipe_id INTEGER REFERENCES recipes(id), servings REAL NOT NULL DEFAULT 1, kcal REAL NOT NULL, protein REAL NOT NULL, carbs REAL NOT NULL, fat REAL NOT NULL);
CREATE TABLE water_log (user_id INTEGER NOT NULL REFERENCES users(id), day TEXT NOT NULL, glasses INTEGER NOT NULL, PRIMARY KEY (user_id, day));
CREATE TABLE collections (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#4FA8A0');
CREATE TABLE collection_recipes (collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE, recipe_id INTEGER NOT NULL REFERENCES recipes(id), PRIMARY KEY (collection_id, recipe_id));
CREATE TABLE notifications (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', link TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE activity_log (id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor_id INTEGER, action TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '');
CREATE INDEX idx_pm_plan ON plan_meals(plan_id); CREATE INDEX idx_ri_recipe ON recipe_ingredients(recipe_id); CREATE INDEX idx_gi_list ON grocery_items(list_id); CREATE INDEX idx_nl_user ON nutrition_log(user_id, day);
