# PlateWise

A meal planner and grocery list for one household, in three steps: plan the week, shop from the list, cook from the recipe. Recipes are dropped on a week and the calories and cost add up as you go; the shopping list is built from the plan, sorted by aisle and priced at the store you pick; the recipe page scales its ingredients to the servings you are cooking and puts the method under them.

The three steps are on the page as well as in the app: a strip at the top of the plan, the list and the recipe says where you are.

| Screenshot | What it shows |
| --- | --- |
| ![The week plan](docs/screenshots/01-week-plan.png) | The week plan: seven days of breakfast, lunch and dinner, the calories and cost per day, the budget bar and how much of the week is cooked. |
| ![A recipe for the planned servings](docs/screenshots/02-recipe.png) | A recipe opened from a planned meal: the ingredients are already scaled to the servings planned, with the method below them. |
| ![The shopping list](docs/screenshots/03-grocery-list.png) | The shopping list built from the plan: one line per ingredient with the quantity the week needs, grouped by aisle, with a tick-off and a running total. |
| ![The week plan at phone width](docs/screenshots/04-week-plan-phone.png) | The same week at 390 px: the days stack and the page keeps its width. |

The database that ships with the app is made-up sample data: invented recipes, invented households and invented prices, for a fictional shop. Nothing in it is a real product or a real price.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

## Diagrams

The four design diagrams for the project, drawn before the build, are in `docs/`:

![Use case diagram](docs/01-use-case-diagram.png)
![Activity diagram](docs/02-activity-diagram.png)
![Sequence diagram](docs/03-sequence-diagram.png)
![Data flow diagram](docs/04-data-flow-diagram.png)

## Licence

MIT, in [LICENSE](LICENSE).
