# Plan (PlateWise, meal planner)

## Users
| User | What they do |
| --- | --- |
| Home cook | Plans the week, browses and cooks recipes, builds the shopping list, tracks the pantry, nutrition and water, manages the household |
| Editor | Writes recipes with live nutrition, manages the ingredient catalogue |
| Admin | Reviews and publishes recipes, sees dashboard and reports, sets store prices, manages people and settings |

## Look
Layout follows the real meal-planning apps: Mealime's weekly plan and grocery list grouped by aisle, Paprika's recipe cards and cook mode, Yummly's recipe browser with filters, Eat This Much's calorie and macro targets. Mealime green #5EBD21 with teal #4FA8A0 (primary buttons, active menu, rings), Paprika red #D10505 with charcoal #373737 (meat aisle, warnings, text), Yummly orange #E16120 and teal #3A9691 (recipe cards, accents), Eat This Much amber #B56800 (budget and macros). Cream page #FBF8F3 with a light cream left rail; dark mode uses charcoal surfaces with light green.

## Rules (M1-M20)
- M1  a recipe that contains an allergen of the cook or of a household member cannot be planned or cooked without an explicit override
- M2  a diet (vegetarian, vegan, pescatarian, gluten free, dairy free, keto) hides every recipe with a blocked ingredient
- M3  servings scale every ingredient in proportion; the plan uses the household portion sum
- M4  nutrition per serving is the sum of ingredient nutrition divided by the recipe servings
- M5  cost per serving is the sum of ingredient prices (cheapest store) divided by servings
- M6  one day holds at most 5 meals and one slot (breakfast, lunch, dinner, snack) holds at most 2
- M7  the same recipe cannot be planned twice on one day, and a locked plan cannot be edited
- M8  the grocery list adds the same ingredient from all meals into one line and rounds the amount up to a buyable pack
- M9  the pantry is subtracted from the list before shopping; what is covered shows as "in pantry"
- M10 the list is grouped by store aisle in walking order
- M11 the weekly cost is compared with the household budget: warning at 90 %, over at 100 %
- M12 a pantry item that expires within 3 days is flagged and the planner suggests recipes that use it
- M13 auto-plan fills empty slots with no recipe repeated within the plan, cuisines varied and prep time below the weekday cap (45 min Mon-Fri)
- M14 a day is on target when calories are within 10 % of the goal and protein is at least 90 % of its goal
- M15 a leftover meal copies a cooked dinner to the next day's lunch at no extra shopping
- M16 cooking a meal removes its ingredients from the pantry (never below zero) and logs the nutrition
- M17 a rating needs a recipe the cook has cooked; one rating per cook and recipe
- M18 a recipe becomes published only with at least 2 ingredients, 2 steps and a title of 4 characters; editors send it to review, admins publish
- M19 water goal counts glasses per day, 0 to 20
- M20 a household has at most 8 members and every member portion is 0.5 to 2.0

## Data (24 tables)
activity_log, households, plan_meals, recipes, collection_recipes, ingredients, plans, settings, collections, members, ratings, store_prices, favorites, notifications, recipe_ingredients, stores, grocery_items, nutrition_log, recipe_steps, users, grocery_lists, pantry_items, recipe_tags, water_log

## Demo data
First run builds 53 people (admin, editors, cooks), 95 ingredients, 4 stores, 92 recipes (3 waiting for review), about 1,450 planned meals, 1,390 diary rows and 483 pantry items.

## Pages
Cook: Home, Meal plan, Recipes, Recipe and cook mode, Grocery list, Pantry, Nutrition, Collections, Household, Alerts. Editor: My recipes, Write a recipe, Ingredients. Admin: Review queue, Dashboard, Reports, Store prices, People, Activity, Settings.
