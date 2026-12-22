"""Source text: the follow loop's own lines are cut out and run in node, as the loop needs a whole page round it.

The companion stays on a card that is drawn again with a state class on it (companionscroll in CI on aa33d0ed86).

A Notes redraw replaces every row. The companion found its row again by path and exact class list, and a row comes back
with `rail-subject` (the note the rail shows) or `row-shell` (out of view): it took its card for gone, and dissolved to a
perch 825 px away. A row is the same one by its own `data-id` too; another panel in the same place still is not (INBOX 521)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests.test_companion_landing_1683k import needs_node

FOLLOW = (Path(__file__).resolve().parents[1] / "frontend/js/avatars-follow.js").read_text(encoding="utf-8")


def _again(rows: list[dict], glue: dict, what: str = "g.el.isConnected ? g.el.name : null") -> str | None:
    """The row the follow loop takes for its panel, given the rows on the page now (each its path, id, class and width)."""
    at = FOLLOW.index("function nameMarkBuddyPanelAgain(g) {")
    block = FOLLOW[at : re.compile(r"^  \}\n", re.M).search(FOLLOW, at).end()] + "nameMarkBuddyPanelAgain(g);"
    js = (
        f"const rows = {json.dumps(rows)}.map((r) => ({{ ...r, isConnected: true, className: r.cls, dataset: r.id ? {{ id: r.id }} : {{}},"
        " getBoundingClientRect: () => ({ width: r.w }) }));"
        "const CSS = { escape: (s) => s };"
        "const document = { querySelector: (sel) => { const m = sel.match(/^(.*)\\[data-id=\"(.*)\"\\]$/);"
        " return rows.find((r) => m ? r.id === m[2] && r.path.startsWith(m[1]) : r.path === sel) || null; } };"
        f"const was = {json.dumps(glue)};"
        "const g = { sel: was.path, cls: was.cls, w: was.w, el: { isConnected: false, dataset: was.id ? { id: was.id } : {} } };"
        "const nmb = { spot: { anchor: g.el, edge: { el: g.el, y: 7 } } };"
        f"{block}"
        f"console.log(JSON.stringify({what}));"
    )
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def _row(name: str, n: int, note: str = "", cls: str = "", w: int = 804) -> dict:
    return {"name": name, "path": f"#entry-list > li:nth-of-type({n})", "id": note, "cls": cls, "w": w}


@needs_node
def test_its_row_drawn_again_with_a_state_class_is_still_its_row() -> None:
    for cls in ("", "rail-subject", "row-shell", "rail-subject is-fresh"):
        assert _again([_row("one", 1, "16"), _row("two", 2, "15", cls)], _row("was", 2, "15")) == "two", cls


@needs_node
def test_moved_down_by_a_new_row_it_is_found_by_its_id_when_its_place_is_another() -> None:
    rows = [_row("new", 1, "17"), _row("one", 2, "16", "rail-subject"), _row("two", 3, "15", "row-shell")]
    assert _again(rows, _row("was", 2, "15")) == "two"


@needs_node
def test_another_panel_in_its_place_is_not_its_panel() -> None:
    assert _again([_row("topic", 2, "", "wb-map-topic")], _row("was", 2, "", "wb-note")) is None
    assert _again([_row("other", 2, "9", "row-shell")], _row("was", 2, "15")) is None
    assert _again([_row("narrow", 2, "15", "", 300)], _row("was", 2, "15")) is None
    assert _again([_row("other", 2, "9")], _row("was", 2, "15")) is None


@needs_node
def test_a_new_row_above_with_no_state_class_does_not_hand_it_another_note() -> None:
    """Measured (a note added elsewhere, 1440x900): on card 14 before the patch, on card 15 after it."""
    rows = [_row("new", 1, "17"), _row("one", 2, "16"), _row("two", 3, "15")]
    assert _again(rows, _row("was", 2, "15")) == "two"


@needs_node
def test_what_it_stands_on_is_the_row_drawn_again_too() -> None:
    """The step aside after a redraw held on to the old row and left it glued to nothing (858, 643 from 810, 555)."""
    kept = _again([_row("two", 2, "15")], _row("was", 2, "15"), "[nmb.spot.anchor.name, nmb.spot.edge.el.name, nmb.spot.edge.y]")
    assert kept == ["two", "two", 7]
