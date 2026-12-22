"""Source text: the wiring and the erase put back need a touch screen; the finger bookkeeping itself is run in node.

Two fingers on a board or a map are the camera, never the tool in hand (docs/DESIGN.md, gestures).

Audit b2: at 390 with touch, pinching with the pen chosen drew a line and saved it each time; the highlighter,
line, arrow, shapes and frame did the same and the eraser deleted what it crossed.
"""

import json
import subprocess
from pathlib import Path

from tests.test_phone_touch import needs_node


def _file(name: str) -> str:
    return (Path(__file__).resolve().parents[1] / "frontend" / "js" / name).read_text(encoding="utf-8")


def _run(script: str) -> list:
    source = _file("whiteboard-gesture.js")
    start = source.index("  function wbTwoFingers(")
    body = source[start : source.index("\n  }\n", start) + 5] + """
const handlers = {};
const seen = [];
const win = {
  PointerEvent: class { constructor(type, init) { Object.assign(this, init, { type, isTrusted: false }); } },
  addEventListener(type, fn) { (handlers[type] ||= []).push(fn); },
};
const board = { isConnected: true, closest: (s) => (s === "#whiteboard-container" ? board : null),
  dispatchEvent(e) { seen.push(["sent", e.type, e.pointerId]); } };
wbTwoFingers(win);
function fire(type, pointerId, extra = {}) {
  let stopped = false;
  const event = { type, pointerId, pointerType: "touch", isTrusted: true, isPrimary: pointerId === 1, target: board,
    stopPropagation() { stopped = true; }, ...extra };
  for (const fn of handlers[type] || []) fn(event);
  seen.push([type, pointerId, stopped ? "stopped" : "heard"]);
}
""" + script + "console.log(JSON.stringify(seen));\n"
    result = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


@needs_node
def test_a_second_finger_cancels_the_first_and_neither_reaches_a_tool():
    seen = _run("""
fire("pointerdown", 1); fire("pointermove", 1); fire("pointerdown", 2); fire("pointermove", 1);
fire("pointermove", 2); fire("pointerup", 2); fire("pointermove", 1); fire("pointerup", 1);
fire("pointerdown", 1); fire("pointermove", 1);
""")
    assert seen == [
        ["pointerdown", 1, "heard"], ["pointermove", 1, "heard"],
        ["sent", "pointercancel", 1], ["pointerdown", 2, "stopped"],
        ["pointermove", 1, "stopped"], ["pointermove", 2, "stopped"], ["pointerup", 2, "stopped"],
        ["pointermove", 1, "stopped"], ["pointerup", 1, "stopped"],
        ["pointerdown", 1, "heard"], ["pointermove", 1, "heard"],
    ]


@needs_node
def test_a_mouse_and_a_pen_are_left_alone():
    seen = _run("""
fire("pointerdown", 1, { pointerType: "pen" }); fire("pointerdown", 2, { pointerType: "mouse", isPrimary: true });
fire("pointermove", 1, { pointerType: "pen" });
""")
    assert [row[2] for row in seen] == ["heard", "heard", "heard"]


def test_the_board_wires_it_and_a_cancelled_erase_is_put_back():
    assert "wbTwoFingers(window);" in _file("whiteboard-pan.js")
    source = _file("whiteboard-pointer.js")
    erase = source[source.index("function wbEraseSettle(back)"):]
    erase = erase[: erase.index("function wbEraseAt(")]
    assert 'addEventListener("pointercancel", () => wbEraseSettle(true))' in erase and "wbUndo()" in erase


@needs_node
def test_the_hand_the_lasso_and_the_brushes_own_the_drag():
    """Audit b2: with the hand tool a drag from the middle of a sticky moved and saved the sticky."""
    line = next(row for row in _file("whiteboard.js").splitlines() if row.startswith("const wbToolTakesDrag = "))
    body = 'const WB_BRUSH_TOOLS = new Set(["draw"]);\nconst window = {};\n' + line + """
console.log(JSON.stringify(["pan", "lasso", "draw", "select", "sticky"].map((t) => { window.currentTool = t; return wbToolTakesDrag(); })));
"""
    result = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [True, True, True, False, False]


def test_every_item_drag_asks_who_owns_it():
    assert _file("whiteboard.js").count("!wbToolTakesDrag()") == 1, "note cards"
    items = _file("whiteboard-items.js")
    assert "if (wbToolTakesDrag()) return false;" in items and "!wbToolTakesDrag())" in items, "objects, topics and grips"


@needs_node
def test_letters_typed_while_a_new_item_is_saving_are_held():
    source = _file("whiteboard-gesture.js")
    start = source.index("  function wbHoldTyping(")
    body = source[start : source.index("\n  }\n", start) + 5] + """
let listener = null;
const win = { addEventListener(t, fn) { listener = fn; }, removeEventListener() { listener = null; } };
const release = wbHoldTyping(win);
const eaten = [];
function key(k, extra = {}) {
  listener({ key: k, target: { tagName: "BODY" }, preventDefault() { eaten.push(k); }, stopImmediatePropagation() {}, ...extra });
}
[" ", "B", "u", "x", "Backspace", "d", " ", "1", "Tab", "Escape"].forEach((k) => key(k));
key("z", { ctrlKey: true });
key("q", { target: { tagName: "INPUT" } });
console.log(JSON.stringify([release(), listener === null, eaten.includes("Tab")]));
"""
    result = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == ["Bud 1", True, False]


def test_stickies_text_boxes_and_drawn_shapes_hold_the_typing():
    textedit = _file("whiteboard-textedit.js")
    for maker in ("async function wbCreateSticky(", "async function wbCreateTextBox("):
        body = textedit[textedit.index(maker) :]
        body = body[: body.index("\n  }\n")]
        assert body.index("wbHoldTyping()") < body.index("await wbCreateObject("), maker
    strokes = _file("whiteboard-strokes.js")
    assert strokes.index("wbHoldLabel(") < strokes.index("await wbInstances.outbox.createSketch(")
    assert "wbTypeOnShape(e)" in _file("whiteboard-menus-keys.js")


def test_a_presented_board_draws_no_text_box_outline():
    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = css.index(".wb-object-text:is(:hover, .wb-selected, .wb-text-editing")
    assert ":not(.wb-presenting *)" in css[start : css.index("{", start)]


@needs_node
def test_a_picture_of_a_board_takes_the_screens_line_breaks():
    source = _file("whiteboard-text-more.js")
    start = source.index("  function lineUp(")
    body = source[start : source.index("\n  }\n", start) + 5] + """
const word = (text, left, top) => ({ text, left, right: left + text.length * 8, top, height: 20 });
console.log(JSON.stringify(lineUp([word("Store", 10, 10), word("review", 58, 10), word("week:", 10, 34),
  word("wor", 58, 34), word("ld", 82, 35)]).map((l) => [l.text, l.left, l.top])));
"""
    result = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [["Store review", 10, 10], ["week: world", 10, 34]]


def test_a_picture_of_a_board_writes_in_the_boards_face():
    source = _file("whiteboard-export.js")
    words = source[: source.index("  function wbExportPaint(")]
    assert 'fontFamily = "sans-serif"' not in words and 'font-family="sans-serif"' not in words
