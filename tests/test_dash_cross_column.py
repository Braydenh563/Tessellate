"""A widget dragged to another dashboard column lands there and stays (the owner, 2026-12-13).

"I cant move widgets to the other row??" Columns came from the saved order alone (L-general-445), shared out
by count, so a drag that put Convert under Focus in the first column reordered the list and the count put it
back in the middle; three other cards changed column with it (`dashx.js` at 2000px: Convert to column 2 of 5
when dropped in column 1, Calculator, Alarm and Clock each one column on). A card's column is now saved with
the layout (`columns`), chosen by the pointer's x on a drag or by Move left and Move right in the head's menu,
and a saved column still never changes with heights or load order.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

DASH = frontend_text("dashboard.js")
WIDGETS = frontend_text("dashboard-widgets.js")


def _fn(name: str) -> str:
    start = DASH.index(f"function {name}(")
    return DASH[start : DASH.index("\n}\n", start) + 3]


def _read() -> str:
    """`sizeDashWidgets.read = function ...};` (the reads of a sizing; the function itself places), with the
    `letGo` it calls (L-ui-modernisation-477: a new grid width lets the placements go for the read)."""
    start = DASH.index("sizeDashWidgets.read = function")
    widgets = frontend_text("dashboard-widgets.js")
    let_go = widgets.index("sizeDashWidgets.letGo = ")
    return widgets[let_go : widgets.index("\n};\n", let_go) + 4] + DASH[start : DASH.index("\n};\n", start) + 4]


def _prop(name: str) -> str:
    """A `renderDashboard.<name> = function ...};` from dashboard-widgets.js (properties keep the global scope flat)."""
    start = WIDGETS.index(f"renderDashboard.{name} = ")
    return WIDGETS[start : WIDGETS.index("\n};\n", start) + 4]


STUB = """
const names = ["focus","stopwatch","convert","calculator","alarm","clock"];
function makeCards(heightOf) {
  return names.map((name, i) => ({ dataset: { widget: name }, style: {}, classList: { contains: () => false },
    getBoundingClientRect: () => ({ height: heightOf(name) }) }));
}
function place(cards, cols, pins) {
  global.$ = () => ({ closest: () => null, querySelectorAll: () => cards, classList: { add() {} } });
  global.getComputedStyle = () => ({ getPropertyValue: () => "1px", rowGap: "0px", columnGap: "16px",
    gridTemplateColumns: new Array(cols).fill("300px").join(" ") });
  sizeDashWidgets.heights = new WeakMap();
  sizeDashWidgets.placed = new Map();
  sizeDashWidgets.pins = pins;
  sizeDashWidgets();
  return Object.fromEntries(cards.map((c) => [c.dataset.widget, c.style.gridColumn]));
}
"""


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_a_saved_column_places_the_card_there_whatever_its_order_or_height() -> None:
    script = _fn("sizeDashWidgetSpan") + _fn("sizeDashWidgets") + _read() + STUB + """
const pins = { focus: 0, stopwatch: 1, convert: 0, calculator: 2 };
const a = place(makeCards((n) => 100 + n.length * 20), 3, pins);
const b = place(makeCards((n) => 900 - n.length * 60), 3, pins);
const four = place(makeCards(() => 200), 4, { convert: 3 });
const one = place(makeCards(() => 200), 1, { convert: 2 });
console.log(JSON.stringify({ a, b, four, one }));
"""
    got = _node(script)
    assert got["a"]["convert"] == "1 / span 1", got
    assert got["a"]["calculator"] == "3 / span 1" and got["a"]["stopwatch"] == "2 / span 1"
    assert got["a"] == got["b"], "heights never move a card"
    assert got["four"]["convert"] == "4 / span 1"
    # One column (a phone): a saved column that does not fit falls back to the only one.
    assert set(got["one"].values()) == {"1 / span 1"}


def test_a_drag_takes_the_column_under_the_pointer_and_stacks_by_y() -> None:
    """The dragover is the grid's, so the empty space under a short column takes a drop too."""
    script = _fn("sizeDashWidgetSpan") + _fn("sizeDashWidgets") + _read() + "const renderDashboard = {};\n" + _prop("columnsNow") + _prop("dragOver") + """
global.performance = { now: () => 1e9 };
let dashDragLockUntil = 0;
const order = ["focus","stopwatch","convert","clock"];
const col = { focus: 0, stopwatch: 1, convert: 1, clock: 0 };
const top = { focus: 0, stopwatch: 0, convert: 300, clock: 400 };
let kids = [];
const grid = {
  getBoundingClientRect: () => ({ left: 100, top: 0 }),
  querySelectorAll: () => kids,
  insertBefore(el, ref) { kids = kids.filter((k) => k !== el); const i = ref ? kids.indexOf(ref) : kids.length; kids.splice(i, 0, el); kids.forEach((k, j) => (k.nextSibling = kids[j + 1] || null)); },
  closest: () => null, classList: { add() {} },
};
kids = order.map((name) => ({ dataset: { widget: name }, classList: { contains: () => false },
  style: { gridColumn: `${col[name] + 1} / span 1` },
  getBoundingClientRect: () => ({ top: top[name], height: 280 }) }));
kids.forEach((k, j) => (k.nextSibling = kids[j + 1] || null));
global.$ = () => grid;
global.getComputedStyle = () => ({ getPropertyValue: () => "1px", rowGap: "0px", columnGap: "16px", gridTemplateColumns: "300px 300px 300px" });
sizeDashWidgets.heights = new WeakMap();
sizeDashWidgets.placed = new Map();
sizeDashWidgets.pins = renderDashboard.columnsNow(grid);
const dragged = kids.find((k) => k.dataset.widget === "convert");
// Over the first column (x 100..400), between focus (0..280) and clock (400..680).
renderDashboard.dragOver({ clientX: 250, clientY: 350 }, dragged, grid);
const between = { pins: { ...sizeDashWidgets.pins }, order: kids.map((k) => k.dataset.widget), col: dragged.style.gridColumn };
// Below everything in the third, empty column (x 732..1032).
dashDragLockUntil = 0;
renderDashboard.dragOver({ clientX: 900, clientY: 2000 }, dragged, grid);
console.log(JSON.stringify({ between, empty: { ...sizeDashWidgets.pins }, col3: dragged.style.gridColumn }));
"""
    got = _node(script)
    assert got["between"]["pins"]["convert"] == 0 and got["between"]["col"] == "1 / span 1", got
    assert got["between"]["order"].index("focus") < got["between"]["order"].index("convert") < got["between"]["order"].index("clock")
    # The other cards keep the columns they had when the drag began.
    assert got["between"]["pins"]["stopwatch"] == 1 and got["between"]["pins"]["clock"] == 0
    assert got["empty"]["convert"] == 2 and got["col3"] == "3 / span 1"


def test_the_drop_saves_every_card_column_and_the_head_menu_moves_across() -> None:
    drag = WIDGETS[WIDGETS.index('card.addEventListener("dragend"') :][:400]
    assert "columns: renderDashboard.columnsNow(grid)" in drag
    assert "grid.ondragover = " in WIDGETS and "renderDashboard.dragOver(e, dragged, grid)" in WIDGETS
    #: The menu is dash-edit.js's since 2026-12-22 (one mode, and the same rows on a right-click).
    tools = frontend_text("dash-edit.js")
    assert "Move left" in tools and "Move right" in tools and "columns: { ...columns, [name]: to }" in tools
    assert "sizeDashWidgets.pins = " in WIDGETS


def test_the_layout_keeps_columns() -> None:
    from tessellate.api.routes_settings import DashboardLayout

    layout = DashboardLayout(order=["convert"], columns={"convert": 2})
    assert layout.columns == {"convert": 2}
    with pytest.raises(ValueError):
        DashboardLayout(columns={"convert": -1})
    with pytest.raises(ValueError):
        DashboardLayout(columns={"convert": 40})
