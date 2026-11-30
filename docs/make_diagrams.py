"""Regenerate the four PlateWise diagrams (needs Graphviz `dot` and matplotlib).

    python docs/make_diagrams.py
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "DejaVu Sans"
HEAD = f'bgcolor="white"; node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#54657a"];'

USE_CASE = f"""digraph usecase {{ rankdir=LR; {HEAD}
  cook [label="Home cook", shape=box, style="rounded,filled", fillcolor="#E3F3D3"];
  ed [label="Editor", shape=box, style="rounded,filled", fillcolor="#E6E6E6"];
  adm [label="Admin", shape=box, style="rounded,filled", fillcolor="#FFE9C2"];
  node [shape=ellipse, style=filled, fillcolor="white", color="#5EBD21"];
  a1 [label="Plan the week, auto-fill"]; a2 [label="Cook with timers"]; a3 [label="Shopping list by aisle"]; a4 [label="Pantry, nutrition, water"];
  node [color="#4FA8A0"];
  b1 [label="Write recipes"]; b2 [label="Ingredient catalogue"];
  node [color="#E16120"];
  c1 [label="Review and publish"]; c2 [label="Dashboard and reports"]; c3 [label="Store prices, people"];
  cook -> a1; cook -> a2; cook -> a3; cook -> a4; ed -> b1; ed -> b2; adm -> c1; adm -> c2; adm -> c3;
}}"""

DATA_FLOW = f"""digraph dfd {{ rankdir=LR; {HEAD}
  user [label="Cook, editor or admin", shape=box];
  web [label="Browser app\\n(HTML, CSS, JS)", shape=ellipse, style=filled, fillcolor="#DCE8FF"];
  api [label="JSON API", shape=ellipse, style=filled, fillcolor="#E6E6E6"];
  hub [label="PlateWiseHub\\nrules M1-M20", shape=ellipse, style=filled, fillcolor="#D5F2D5"];
  db [label="SQLite\\n24 tables", shape=cylinder, style=filled, fillcolor="#FFF1CC"];
  user -> web [label="clicks"]; web -> api [label="fetch"]; api -> hub [label="call"]; hub -> db [label="SQL"]; db -> hub; hub -> api; api -> web [label="JSON"];
}}"""

ACTIVITY = f"""digraph act {{ rankdir=TB; {HEAD} node [shape=box, style="rounded,filled", fillcolor="white", color="#5EBD21"];
  subgraph cluster_u {{ label="Home cook"; style=filled; fillcolor="#F4F4F4"; a1 [label="Pick or auto-fill meals"]; a2 [label="Build the shopping list"]; a3 [label="Shop and finish"]; a4 [label="Cook and rate"]; }}
  subgraph cluster_s {{ label="System"; style=filled; fillcolor="#E3F3D3"; b1 [label="M1, M2, M6, M7: allergens, diet, limits"]; b2 [label="M8-M10: merge, subtract pantry, aisles"]; b3 [label="Pantry updated, M11 budget check"]; b4 [label="M16, M17: use pantry, log nutrition"]; }}
  a1 -> b1 -> a2 -> b2 -> a3 -> b3 -> a4 -> b4;
}}"""

def render_dot(name: str, src: str) -> None:
    path = os.path.join(HERE, name + ".dot")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", path, "-o", os.path.join(HERE, name + ".png")], check=True)


def sequence() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    actors = ["Cook", "Browser", "API", "PlateWiseHub", "SQLite"]
    msgs = [(0, 1, "click Finish and log it"), (1, 2, "POST /api/cook"), (2, 3, "cook()"), (3, 4, "read meal and recipe lines"), (4, 3, "ingredients"), (3, 4, "UPDATE pantry (M16)"), (3, 4, "INSERT nutrition_log"), (3, 2, "calories and items used"), (2, 1, "JSON"), (1, 0, "toast, diary opens")]
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, a in enumerate(actors):
        ax.text(i, 0.3, a, ha="center", fontsize=11, bbox=dict(boxstyle="round", fc="#DCE8FF", ec="#5EBD21"))
        ax.plot([i, i], [0, -len(msgs) - 0.5], color="#9ca3af", lw=1, ls="--")
    for n, (a, b, t) in enumerate(msgs):
        y = -n - 0.5
        ax.annotate("", xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle="->", color="#5EBD21"))
        ax.text((a + b) / 2, y + 0.1, t, ha="center", fontsize=9)
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(-len(msgs) - 1, 1)
    ax.axis("off")
    fig.savefig(os.path.join(HERE, "03-sequence-diagram.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    render_dot("01-use-case-diagram", USE_CASE)
    render_dot("02-activity-diagram", ACTIVITY)
    render_dot("04-data-flow-diagram", DATA_FLOW)
    sequence()
