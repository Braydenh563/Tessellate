"""Dashboard cards keep their column while the page scrolls (the owner, 2026-12-07).

"the calculator widget keeps moving from left to right every time I scroll up and down, widgets should
stay where they are positioned if not being edited". The grid placed its own cards (`row dense`), so any
card's height change re-packed every card: measured, 26 of 33 cards changed column after three grew and the
page scrolled (`scratchpad/ui-sweeps/dashstay.js`, 0 after). These read the placement's shape in the source
because the sweep needs a browser; the sweep is the behaviour check.
"""

from __future__ import annotations

from tests._app_js import frontend_text

DASH = frontend_text("dashboard.js")


def _fn(name: str) -> str:
    start = DASH.index(f"function {name}(")
    return DASH[start : DASH.index("\n}\n", start) + 3]


def _read() -> str:
    """`sizeDashWidgets.read = function ...};` (the reads of a sizing; the function itself places)."""
    start = DASH.index("sizeDashWidgets.read = function")
    return DASH[start : DASH.index("\n};\n", start) + 4]


def _let_go() -> str:
    """`sizeDashWidgets.letGo = ...;` (L-ui-modernisation-477: a new grid width lets the placements go for the read)."""
    widgets = frontend_text("dashboard-widgets.js")
    start = widgets.index("sizeDashWidgets.letGo = ")
    return widgets[start : widgets.index("\n};\n", start) + 4]


def test_each_card_is_placed_in_a_kept_column() -> None:
    body = _fn("sizeDashWidgets")
    assert "card.style.gridColumn = " in body and "card.style.gridRowStart = " in body
    # Only an edit (order, width, the set of cards) or a new column count chooses columns again: the
    # columns are kept per shape (L-ui-modernisation-403 made it a map of shapes, keyed by widget name).
    assert "let columnOf = placed.get(shape) || new Map();" in body
    assert "card.dataset.widget" in body and 'classList.contains("wide")' in body


def test_a_drag_reorder_places_the_cards_again() -> None:
    # The handler moved from each card to the grid (renderDashboard.dragOver in dashboard-widgets.js, owner
    # 2026-12-13); the intent is the same.
    widgets = frontend_text("dashboard-widgets.js")
    start = widgets.index("renderDashboard.dragOver = function")
    body = widgets[start : widgets.index("\n};\n", start)]
    assert body.index("grid.insertBefore(dragged, ref);") < body.index("sizeDashWidgets();")


def test_a_card_still_loading_does_not_fix_the_columns() -> None:
    """L-ui-modernisation-403, the owner: "the widget layout looked different so I went to edit layout,
    but then canceled it and it looked different after that without changing anything". The columns were
    chosen once at the 1.2s settle, when slow widgets were still skeletons, and kept; the redraw after Done
    chose them again with every card drawn. Measured with widget data held 2s: 6 of 11 cards in another
    column after Done, while the reload kept the skeleton's columns (`scratchpad/ui-sweeps/dashstay.js` phase
    four). A card on its skeleton (`aria-busy` on its body) is part of the shape, so its drawing places the
    cards again; a shape seen before (the view after Done) takes its columns back by widget name, not by
    card element."""
    body = _fn("sizeDashWidgets")
    # L-general-445 (owner 2026-12-12) moved the intent on: the 403 fix re-placed the cards when a busy
    # card drew, which is itself a move. Now the shape is the saved order and spans only, so no card's
    # loading, height or landing order can change a column.
    shape = body[body.index("const shape = ") :].split("\n", 1)[0]
    assert "busy" not in body and "aria-busy" not in body and "heights[i]" not in shape
    assert "columnOf.get(card.dataset.widget)" in body and "columnOf.set(card.dataset.widget, col)" in body
    assert "columnOf.get(card)" not in body
    assert "sizeDashWidgets.placed = new Map();" in DASH


def test_the_constellation_is_its_full_height_when_it_first_draws() -> None:
    """L-ui-modernisation-408: a slow load packed the cards differently from a fast one. The constellation's
    colour key asked for the note counts a second time after the card drew; with the counts slower than the
    request window (2 s) that was a second request, so the card grew 394 to 413px two seconds after it left
    its skeleton, under columns already chosen for the shorter card (`dashstay.js` phase four, widget data
    2 s late). The key is drawn from the counts the card was drawn from, in the same pass."""
    art = frontend_text("dash-art.js")
    start = art.index("async function renderArtWidget(body) {")
    body = art[start : art.index("async function artOpenView(", start)]
    assert body.count("fetchDashStats(") == 1, "one request for the counts, before anything is drawn"
    # The key holds only what the sky could not name since 2026-12-22, from the same counts.
    assert "const counts = (stats.categories || [])" in body and "groups.slice(0, CATEGORIES), groups.slice(CATEGORIES)" in body
    legend = art[art.index("function artLegend(") :][:2600]
    assert "...artRest" in legend and "fetchDashStats" not in legend.split("\n  }\n", 1)[0]


def test_columns_are_the_same_whatever_loads_first_or_how_tall() -> None:
    """L-general-445 (owner 2026-12-12: "the widgets keep changing location and row"), run under node
    against the real function with stub cards: the same saved order drawn three ways (all heights known,
    heights landing one by one in reverse, and every height changed) gives the same column for every card."""
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    script = (
        _fn("sizeDashWidgetSpan")
        + _fn("sizeDashWidgets")
        + _read()
        + _let_go()
        + """
sizeDashWidgets.heights = new WeakMap();
sizeDashWidgets.placed = new Map();
const names = ["stats","streak","art","pinned","night","focus","tag-cloud","mix","clock","alarm","calculator","convert"];
const wide = new Set(["art"]);
function run(heightOf, landed, busy) {
  sizeDashWidgets.placed = new Map();
  const cards = names.map((name) => {
    const style = {};
    const card = { dataset: { widget: name }, style, classList: { contains: (c) => c === "wide" && wide.has(name) },
      querySelector: () => ({ hasAttribute: () => busy(name) }),
      getBoundingClientRect: () => ({ height: landed(name) ? heightOf(name) : 0 }) };
    return card;
  });
  global.$ = () => ({ closest: () => null, querySelectorAll: () => cards, classList: { add() {} } });
  global.getComputedStyle = () => ({ getPropertyValue: () => "1px", rowGap: "0px", columnGap: "16px", gridTemplateColumns: "300px 300px 300px" });
  sizeDashWidgets.heights = new WeakMap();
  sizeDashWidgets();
  return Object.fromEntries(cards.map((c) => [c.dataset.widget, c.style.gridColumn || null]));
}
const all = run((n) => 100 + n.length * 20, () => true, () => false);
const steps = [];
for (let k = 1; k <= names.length; k++) {
  const done = new Set(names.slice(-k));
  steps.push(run((n) => 50 + n.length * 70, (n) => done.has(n), (n) => !done.has(n)));
}
const tall = run((n) => 900 - n.length * 30, () => true, () => false);
const bad = [];
for (const s of [...steps.slice(-1), tall]) for (const n of names) if (s[n] !== all[n]) bad.push(n);
// a card still at 0px is placed later in the same column
for (const s of steps) for (const n of names) if (s[n] && s[n] !== all[n]) bad.push(n);
console.log(JSON.stringify({ bad, columns: all }));
"""
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["bad"] == []
    assert len({v.split(" ")[0] for v in result["columns"].values()}) == 3
