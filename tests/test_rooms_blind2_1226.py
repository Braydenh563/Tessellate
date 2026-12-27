"""Source text: where a box is held, how words share a cell and which fold is drawn are a browser's layout.

The second blind test of a name's page and the Find box (2026-12-26). The rest runs the code under node."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import INDEX_HTML, frontend_text
from tests._css_paths import CSS_DIR

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False, timeout=30)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def _function(source: str, start: str) -> str:
    """One top-level statement, from its first words to the brace that closes a function, or to its line's end."""
    body = source[source.index(start) :]
    return body[: body.index("\n}\n") + 3] if start.startswith("function") else body[: body.index("\n")]


def _layouts(*pages: dict) -> list[dict]:
    page = frontend_text("entity-page.js")
    script = f"""
    const entityRoom = {{ seen: null, touched: new Set() }};
    const entityOpenItems = (page) => page.open_items;
    {_function(page, "const entityKey")}
    {_function(page, "function entityLayout")}
    const out = {json.dumps(pages)}.map((p) => {{
      if (p.tick) entityRoom.touched.add(p.tick);
      const rows = entityLayout({{ open_items: p.open, done_lately: p.done, parts: {{ promises: {{ items: p.promises }} }} }});
      return Object.fromEntries(Object.entries(rows).map(([part, list]) => [part, list.map((r) => [r.key, r.done])]));
    }});
    console.log(JSON.stringify(out));
    """
    return _node(script)


def _task(text: str, line: int) -> dict:
    return {"kind": "task", "entry_id": 1, "line": line, "text": text}


def test_a_ticked_row_stays_in_its_place_until_the_page_is_next_opened():
    """The rows closed up under the pointer and a double press ticked two different items (d-30)."""
    a, b = _task("a", 1), _task("b", 2)
    ring = {"kind": "reminder", "id": 7, "text": "ring"}
    owed = {"id": 3}
    start = {"open": [a, ring, b], "done": [], "promises": [owed]}
    ticked = {"open": [a, b], "done": [ring], "promises": [owed], "tick": "reminder:7"}
    kept = {"open": [a, b], "done": [{"kind": "promise", "id": 3}, ring], "promises": [], "tick": "promise:3"}
    undone = start
    first, second, third, fourth = _layouts(start, ticked, kept, undone)
    order = ["task:1:1:a", "reminder:7", "task:1:2:b"]
    for rows in (first, second, third, fourth):
        assert [key for key, _ in rows["open"]] == order and [key for key, _ in rows["promises"]] == ["promise:3"]
        assert rows["done"] == []
    assert [done for _, done in second["open"]] == [False, True, False]
    assert third["promises"] == [["promise:3", True]]
    assert [done for _, done in fourth["open"]] == [False, False, False] and fourth["promises"] == [["promise:3", False]]


def test_unticking_in_done_lately_stays_there_too_and_a_deleted_row_goes():
    a, b = _task("a", 1), _task("b", 2)
    start = {"open": [a], "done": [b], "promises": []}
    unticked = {"open": [a, b], "done": [], "promises": [], "tick": "task:1:2:b"}
    gone = {"open": [], "done": [], "promises": []}
    _, second, third = _layouts(start, unticked, gone)
    assert second == {"open": [["task:1:1:a", False]], "promises": [], "done": [["task:1:2:b", False]]}
    assert third["open"] == []


def _placed(row_top: int, toasts: int = 1, width: int = 390, sheet_top: int = 60, controls: tuple = ()) -> dict:
    """toast-place.js run once over a phone's sheet: head at 68 to 125, the ticked row at `row_top`, its other
    controls at `controls` (top, bottom), toasts 110px tall. A box nothing here placed comes back where it was, 100."""
    script = f"""
    const el = (top, bottom, more = {{}}) => ({{ getClientRects: () => [1], getBoundingClientRect: () => ({{ left: 10, right: {width} - 10, top, bottom, width: {width} - 20, height: bottom - top }}), ...more }});
    const head = el(68, 125), row = el({row_top}, {row_top} + 70);
    const sheet = el({sheet_top}, 836, {{ querySelector: (q) => (q === ".sheet-head" ? head : q === ".is-just" ? row : null),
      querySelectorAll: () => {json.dumps([list(c) for c in controls])}.map(([a, b]) => el(a, b)) }});
    const cards = Array.from({{ length: {toasts} }}, (_, i) => el(0, 110, {{ toastUndo: i === 0, toastBorn: i + 1, classList: {{ contains: () => false, toggle: () => false }} }}));
    const style = {{ removeProperty(k) {{ delete this[k]; }} }};
    const box = el(100, 100 + {toasts} * 118 - 8, {{ children: cards, childElementCount: {toasts}, firstElementChild: cards[0], lastElementChild: cards.at(-1), dataset: {{}}, style,
      matches: () => false, contains: () => false, append() {{}}, prepend() {{}} }});
    globalThis.window = globalThis; globalThis.innerWidth = {width}; globalThis.innerHeight = 844;
    globalThis.matchMedia = () => ({{ matches: true }}); globalThis.addEventListener = () => {{}};
    globalThis.afterFrames = (fn) => fn(); globalThis.setTimeout = (fn) => fn();
    globalThis.document = {{ activeElement: null, addEventListener() {{}}, getElementById: (id) => (id === "toast-box" ? box : null),
      querySelectorAll: (q) => (q.startsWith("[data-sheet]") ? [sheet] : []), querySelector: () => null }};
    {frontend_text("toast-place.js")}
    toastPlace();
    const y = !box.dataset.placed ? 100 : style.top === "auto" ? 844 - parseFloat(style.bottom) - box.getBoundingClientRect().height : parseFloat(style.top);
    console.log(JSON.stringify({{ top: y, bottom: y + box.getBoundingClientRect().height }}));
    """
    return _node(script)


@pytest.mark.parametrize("toasts", [1, 2])
@pytest.mark.parametrize("row_top", [160, 420, 700, 760])
def test_a_phone_sheets_undo_covers_neither_the_head_nor_the_row_just_ticked(row_top, toasts):
    """The notice lay over the page's title and close button (m-04, m-21)."""
    at = _placed(row_top, toasts)
    assert at["top"] >= 125 and at["bottom"] <= 844
    assert at["bottom"] <= row_top or at["top"] >= row_top + 70
    if row_top + 70 < 844 - 8 - (toasts * 118 - 8):
        assert at["bottom"] == 844 - 8  # at the foot unless the row is there


def test_a_phone_sheets_undo_goes_above_a_sheet_with_room_over_it():
    """At the foot it lay on the menu's Move to bin and Quit; `toastYield` holds it at the top (12050)."""
    assert _placed(500, sheet_top=334)["top"] == 100


def test_a_phone_sheets_undo_takes_the_blank_part_of_a_tall_sheet():
    """Rows at the foot of the window, nothing between 500 and 700: it goes there, not on them (12050)."""
    at = _placed(200, controls=((200, 500), (700, 836)))
    assert at["top"] >= 500 and at["bottom"] <= 700


def _over_a_dialog(width: int) -> dict:
    """place() run once with a plain notice (no Undo row) over an open dialog, whose Close is at 68 to 125."""
    script = f"""
    const rectAt = (top, bottom) => ({{ left: 10, right: 380, top, bottom, width: 370, height: bottom - top }});
    const el = (top, bottom, more = {{}}) => ({{ getClientRects: () => [1], getBoundingClientRect: () => rectAt(top, bottom), ...more }});
    const shut = el(68, 125);
    const modal = {{ querySelector: (q) => (q === ".sheet-close" ? shut : null), querySelectorAll: () => [] }};
    let held = 0;
    const card = el(100, 210, {{ classList: {{ contains: () => false, toggle: () => false }}, toastBorn: 1, toastTimer: 7 }});
    const style = {{ removeProperty(k) {{ delete this[k]; }} }};
    const box = el(100, 210, {{ children: [card], childElementCount: 1, firstElementChild: card, lastElementChild: card,
      dataset: {{}}, style, matches: () => false, contains: () => false, classList: {{ contains: () => true }} }});
    globalThis.window = globalThis; globalThis.innerWidth = {width}; globalThis.innerHeight = 844;
    globalThis.matchMedia = () => ({{ matches: true }}); globalThis.addEventListener = () => {{}};
    globalThis.afterFrames = (fn) => fn(); globalThis.setTimeout = (fn) => fn();
    globalThis.clearTimeout = () => {{ held += 1; }};
    globalThis.document = {{ activeElement: null, addEventListener() {{}}, getElementById: () => box,
      querySelectorAll: (q) => (q.startsWith(".modal-overlay") ? [modal] : []), querySelector: () => null }};
    {frontend_text("toast-place.js")}
    toastPlace();
    console.log(JSON.stringify({{ top: style.top ?? null, held }}));
    """
    return _node(script)


@pytest.mark.parametrize("width, top", [(390, "133px"), (1440, None)])
def test_a_notice_over_a_dialog_is_placed_without_a_fault(width, top):
    """`settle` read two names of `place`'s own and threw on every notice: the phone's Close stayed covered and a faded
    notice's clock kept running (L-general-6556 run, 2026-12-27)."""
    out = _over_a_dialog(width)
    assert out["held"] == 1
    if top:
        assert out["top"] == top


def test_the_counts_words_share_one_cell_and_each_card_keeps_its_width():
    """Source text: the faults are a browser's layout (d-04, d-05): the stack opening widened the front card and moved its button."""
    css = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")
    assert re.search(r"\.toast-more-open > span \{\s*grid-area: 1 / 1;", css)
    assert not re.search(r"\.toast-more-(?:folded|rest)[^{}]*\{\s*display: (?:none|inline);", css)
    for box in ("#toast-box {", ".toast-host {"):
        assert "align-items: flex-end;" in css[css.index("\n" + box) :].split("}", 1)[0]


def test_a_box_placed_by_the_page_is_held_by_the_edge_its_newest_card_is_at():
    """Source text: which edge is a browser's layout; held by its top, a card opening above pushed the newest down (d-04)."""
    place = frontend_text("toast-place.js")
    assert "anchor(box, at - (card[1] - box.getBoundingClientRect().top))" in place
    assert "born(box.lastElementChild) >= Math.max(" in place


def test_done_lately_is_the_apps_own_fold():
    """Source text: the triangle and the filled bar are the browser's drawing (m-04)."""
    assert 'line.className = "entity-section-title fold-summary";' in frontend_text("entity-page.js")


def test_a_title_starts_near_the_words_that_matched_when_they_are_far_into_it():
    """A phone cut "Seed library: pay the sign maker" before the words searched for (m-12)."""
    long = "Minutes of the spring meeting about the hall, the shelves and the sign maker"
    order = frontend_text("find-order.js")
    short, far, none = _node(
        order + f"\nconsole.log(JSON.stringify([findOrder.title('Seed library: pay the sign maker', ['sign']), findOrder.title({json.dumps(long)}, ['Sign', 'maker']), findOrder.title({json.dumps(long)}, [])]));"
    )
    assert short == "Seed library: pay the sign maker" and none == long
    assert far.startswith("…") and far.index("sign maker") <= 30 and long.endswith(far[1:])


def test_finds_foot_names_both_keys_from_the_shortcuts():
    """Source text: the foot said Ctrl+K while the home box said Ctrl+P."""
    foot = re.search(r'<div class="muted text-sm finder-foot">(.*?)</div>', INDEX_HTML.read_text(encoding="utf-8")).group(1)
    assert '<kbd data-keys="palette"></kbd>' in foot and '<kbd data-keys="findAnything"></kbd>' in foot
    assert "Ctrl" not in foot


def test_a_phones_note_page_goes_with_the_tab_it_stands_over():
    """"Show in graph" from its menu opened the graph under a page that covers the window."""
    shell = frontend_text("phone-gestures.js").split("syncPhoneMoreButton = (tab) => {")[1][:140]
    assert 'if (tab !== prefs.get("activeTab", null)) notePageClose?.();' in shell and "more(tab);" in shell
    change = frontend_text("navigation.js").split("syncPhoneMoreButton?.(activeTabName);")[1][:90]
    assert 'prefs.set("activeTab", name)' in change, "the page asks before the new tab's name is kept"
