"""Source text: windowRows is frontend JS with no module to import, so the test unwraps row-window.js and checks the source it holds.

One windowed list serves the Notes list and the Timeline feed (audit 1028 S16, S53).

`windowRows` (row-window.js) holds every row as a one-element shell and builds
only the ones near the reader. These tests run it under node against a small
fake DOM, a fake `IntersectionObserver` and a fixed clock (timers are queued
and fired by the test, never waited for), so the rules are pinned without a
browser: how many rows are built, which ones come with a visible shell, which
are hollowed when the scroll settles, which are never hollowed, and that a
second `add` (a page of the Timeline) continues the first list's numbering.
The real thing, at 2,000 notes, is measured in the app (see CHANGELOG).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from tests._app_js import JS_DIR
from tests import _js_scope
from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = r"""
//: A browser's declaration block in small: `cssText` reads back what was set one property at a time
//: (the window re-cuts a run's height alone, so a gallery's grid placement stays, L-ui-modernisation-414).
class Style {
  set cssText(text) {
    for (const key of Object.keys(this)) delete this[key];
    for (const part of text.split(';')) {
      const at = part.indexOf(':');
      if (at > 0) this[part.slice(0, at).trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = part.slice(at + 1).trim();
    }
  }
  get cssText() {
    return Object.entries(this).filter(([, v]) => v !== '').map(([k, v]) => `${k.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase())}:${v}`).join(';');
  }
}
class El {
  constructor(tag) {
    this.tag = tag; this.dataset = {}; this.style = new Style(); this.attrs = {}; this.kids = []; this.parent = null;
    this.top = 0; this.height = 100; this.scrollTop = 0; this.tabIndex = -1; this.cls = new Set();
    const cls = this.cls;
    this.classList = { add: (n) => cls.add(n), contains: (n) => cls.has(n) };
  }
  set className(v) { this.cls = new Set(v.split(' ').filter(Boolean)); const c = this.cls; this.classList = { add: (n) => c.add(n), contains: (n) => c.has(n) }; }
  setAttribute(k, v) { this.attrs[k] = v; }
  get parentElement() { return this.parent; }
  get isConnected() { return !!this.parent; }
  get nextElementSibling() { const k = this.parent.kids; return k[k.indexOf(this) + 1] || null; }
  get previousElementSibling() { const k = this.parent.kids; return k[k.indexOf(this) - 1] || null; }
  contains(el) { return el === this; }
  appendChild(node) { (node.frag ? node.kids : [node]).forEach((n) => { n.parent = this; this.kids.push(n); }); return node; }
  replaceWith(next) { const k = this.parent.kids; k[k.indexOf(this)] = next; next.parent = this.parent; this.parent = null; }
  getBoundingClientRect() { return { top: this.top, bottom: this.top + this.height, height: this.height }; }
}
const document = { activeElement: null, createElement: (t) => new El(t), createDocumentFragment: () => Object.assign(new El('frag'), { frag: true }) };
const innerHeight = 800;
const timers = [];
const setTimeout = (fn) => { timers.push(fn); return timers.length; };
const clearTimeout = () => {};
const frames = [];
const afterFrames = (fn) => { frames.push(fn); };
const runFrame = () => frames.splice(0).forEach((fn) => fn());
let io = null;
class IntersectionObserver {
  constructor(cb, opts) { this.cb = cb; this.opts = opts; this.seen = new Set(); io = this; }
  observe(el) { this.seen.add(el); }
  disconnect() { this.off = true; }
}
%(source)s
const heights = new Map();
const built = [];
const root = new El('div'); // the scroller: top 0, bottom 100 (height), moved by the test
root.height = 800;
function make(n, extra = {}) {
  const items = Array.from({ length: n }, (_, i) => ({ id: i + 1 }));
  const list = new El('ul');
  const win = windowRows(root, {
    heights, guess: 50, keyOf: (item) => item.id,
    tag: (li, item) => { li.dataset.id = String(item.id); },
    build: (item, i) => { built.push(item.id); const li = new El('li'); li.height = 0; li.dataset.id = String(item.id); li.setAttribute('n', i); return li; },
    stays: (li) => li === document.activeElement,
    ...extra,
  });
  return { items, list, win };
}
const shells = (list) => list.kids.filter((k) => k.classList.contains('row-shell'));
%(probes)s
"""


def _run(probes: str) -> dict:
    source = _js_scope.unwrapped((JS_DIR / "row-window.js").read_text(encoding="utf-8"))
    match = re.search(r"^const ROW_WINDOW_MARGIN.*?^function windowRows\(.*?^\}\n", source, re.S | re.M)
    assert match, "windowRows is gone from row-window.js (moved out of notes-list.js whole)"
    script = HARNESS % {"source": match.group(0), "probes": probes}
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_a_long_list_is_one_shell_per_row_and_only_the_first_screenful_is_built():
    out = _run("""
const { items, list, win } = make(5000);
win.add(list, items, (item, i) => i < 12);
process.stdout.write(JSON.stringify({
  rows: list.kids.length, shells: shells(list).length, built: built.length,
  shellHeight: shells(list)[0].style.cssText, hidden: shells(list)[0].attrs['aria-hidden'],
  keyed: shells(list)[0].dataset.id,
}));
""")
    assert out["rows"] == 5000 and out["built"] == 12 and out["shells"] == 4988
    assert "visibility:hidden" in out["shellHeight"] and "height:50px" in out["shellHeight"]
    assert out["hidden"] == "true" and out["keyed"] == "13"


def test_shells_that_come_near_are_built_two_a_frame_nearest_the_window_first():
    """L-world-class-844 N4: the observer used to build a shell and five beyond it in one callback (a long
    task per frame at 4x); the stated intent (rows near the reader get built) is kept, the cost per frame is not."""
    out = _run("""
const { items, list, win } = make(100);
win.add(list, items, (item, i) => i < 2);
list.kids.forEach((k, i) => { k.top = i * 100; k.height = 90; });          // the window is 0..800
const near = [list.kids[40], list.kids[10], list.kids[9], list.kids[12]];  // 9 and 10 are the nearest
io.cb(near.map((target) => ({ target, isIntersecting: true, boundingClientRect: target.getBoundingClientRect() })));
const afterCallback = built.length;                                          // nothing built in the callback
const order = [];
let frames_run = 0;
while (frames.length && frames_run < 10) {
  const before = built.length; runFrame(); frames_run++; order.push(built.slice(before));
}
process.stdout.write(JSON.stringify({ afterCallback, order, frames_run }));
""")
    assert out["afterCallback"] == 2, "only the first two, built by add, exist: the callback itself builds nothing"
    # Shells 9, 10 (ids 10, 11) are in the window; 12 (id 13) is just past it; 40 (id 41) is 3,200 px away
    # and is let go. Two a frame, nearest first.
    assert out["order"] == [[10, 11], [13]] and out["frames_run"] == 2


BATCH = """
const { items, list, win } = make(100, { batch: 4 });
win.add(list, items, (item, i) => i < 2);
list.kids.forEach((k, i) => { k.top = i * 100; k.height = 90; });          // the window is 0..800
const see = (...at) => io.cb(at.map((i) => ({ target: list.kids[i], isIntersecting: true, boundingClientRect: list.kids[i].getBoundingClientRect() })));
const drawn = () => list.kids.filter((k) => !k.classList.contains('row-shell')).length;
const log = [];
const step = () => { const b = built.length, d = drawn(); runFrame(); log.push([built.length - b, drawn() - d]); };
"""


def test_a_batch_is_drawn_ahead_two_a_frame_and_lands_in_one_change():
    """L-general-10950: a card a frame was a repaint of the whole page in every frame of a Notes scroll. The rows
    wait off the page until a batch of them is near, and then the page changes once."""
    out = _run(BATCH + """
see(16, 17, 18);            // 800 to 1,000 px under the window: near, and in no hurry
step(); step();             // two drawn, then the third; none on the page
const waiting = frames.length;
see(19);                    // the fourth makes the batch
step();
process.stdout.write(JSON.stringify({ log, waiting, ids: list.kids.slice(16, 20).map((k) => k.dataset.id), twice: built.length - new Set(built).size }));
""")
    assert out["log"] == [[2, 0], [1, 0], [1, 4]]
    assert out["waiting"] == 0, "no frame runs while a drawn part batch waits"
    assert out["ids"] == ["17", "18", "19", "20"] and out["twice"] == 0


def test_a_part_batch_lands_once_rows_stop_arriving_or_one_is_close():
    out = _run(BATCH + """
see(16, 17);
step();
timers.splice(0).pop()();   // the rest timer: nothing more came
step();
see(10);                    // 200 px under the window: at once
step();
process.stdout.write(JSON.stringify(log));
""")
    assert out == [[2, 0], [0, 2], [1, 1]]


def test_a_waiting_row_lands_when_the_scroll_has_come_near_it():
    """A row is reported once, as it enters the margin. A flick was on it before a batch had come: 16 of 100 frames of a
    300px-a-notch scroll had an empty row in view, none before the batches and none with the way travelled counted."""
    out = _run(BATCH + """
see(18);
step();
root.scrollTop = 700;       // nothing new but one more row, 700 px on
see(19);
step();
process.stdout.write(JSON.stringify(log));
""")
    assert out == [[1, 0], [1, 2]]


def test_a_row_asked_for_by_key_is_drawn_afresh_not_from_the_waiting_batch():
    """A note changed while its card waited off the page is shown as it is now."""
    out = _run(BATCH + """
see(16);
step();
win.fill(win.rowFor(17));
process.stdout.write(JSON.stringify([built.filter((id) => id === 17).length, drawn()]));
""")
    assert out == [2, 3]


def test_a_scroll_that_leaves_a_queued_shell_far_behind_drops_it_and_a_stopped_window_builds_nothing():
    out = _run("""
const { items, list, win } = make(100);
win.add(list, items, (item, i) => i < 2);
list.kids.forEach((k, i) => { k.top = i * 100; k.height = 90; });
const far = list.kids[60];                       // 6,000 px down: past the margin
io.cb([{ target: far, isIntersecting: true, boundingClientRect: far.getBoundingClientRect() }]);
runFrame();
const dropped = built.length === 2;
io.cb([{ target: list.kids[5], isIntersecting: true, boundingClientRect: list.kids[5].getBoundingClientRect() }]);
win.stop();
runFrame();
process.stdout.write(JSON.stringify({ dropped, built: built.length }));
""")
    assert out == {"dropped": True, "built": 2}


def test_rows_measured_in_the_first_draw_set_the_height_of_the_shells_made_from_the_guess():
    """L-world-class-844 N4: a guess short of the real height (132 against 167 px) made a flick back up thrash."""
    out = _run("""
const { items, list, win } = make(40, { run: 10 });
const guessed = items.slice(0, 1);
// The three built rows lay out at 170 px; the shells and runs the same add made were cut at 50.
const real = (el) => el.height === 0 ? 170 : el.height;
const add = win.add;
list.appendChild = function (node) { Object.getPrototypeOf(list).appendChild.call(this, node); this.kids.forEach((k) => { if (!k.classList.contains('row-shell')) k.height = 170; }); return node; };
win.add(list, items, (item, i) => i < 3);
runFrame();   // the retune reads after the frame that draws the rows (L-ui-modernisation-367), not inside `add`
const runs = list.kids.filter((k) => k.classList.contains('row-run')).map((k) => k.style.cssText);
process.stdout.write(JSON.stringify({ runs, measured: heights.size }));
""")
    assert out["measured"] == 3
    # Runs of 10 rows at 170 px, not 50 px: 1,700 px each, the last of the 37 left holds 7.
    assert all("height:calc(1700px" in run or "height:calc(1190px" in run for run in out["runs"]), out["runs"]


def test_a_row_far_from_the_window_is_hollowed_once_the_scroll_settles_and_keeps_its_height():
    out = _run("""
const { items, list, win } = make(60);
win.add(list, items, () => true);
list.kids.forEach((k, i) => { k.top = i * 100; k.height = 90 + (i % 2); });   // the window is 0..800
document.activeElement = list.kids[59];                                          // far, but holds focus
list.kids[58].tabIndex = 0;                                                      // far, but the one Tab stop
io.cb([]);                                                                       // a scroll event arms the settle timer
const before = list.kids.filter((k) => !k.classList.contains('row-shell')).length;
timers.splice(0).forEach((fn) => fn()); frames.splice(0).forEach((fn) => fn());  // the timer waits for a frame, then folds
const after = list.kids.map((k, i) => (k.classList.contains('row-shell') ? -1 : i)).filter((i) => i >= 0);
process.stdout.write(JSON.stringify({
  before, after, height: heights.get(46), shellStyle: list.kids[45].style.cssText, hidden: list.kids[45].attrs['aria-hidden'],
}));
""")
    assert out["before"] == 60
    # Row i starts at i * 100; past 800 + 3000 is row 39 onwards. Rows 58 (Tab stop) and 59 (focus) stay.
    assert out["after"] == [*range(39), 58, 59]
    assert out["height"] == 91, "the drawn height is kept for the shell that replaces the row"
    assert "height:91px" in out["shellStyle"] and out["hidden"] == "true"


def test_a_second_add_continues_the_same_list_and_a_stopped_window_does_nothing():
    out = _run("""
const { items, list, win } = make(10);
win.add(list, items.slice(0, 6), (item, i) => i < 1);
win.add(list, items.slice(6), () => false);
const last = list.kids[9];
const filled = win.fill(last);
win.stop();
io.cb([{ target: list.kids[3], isIntersecting: true, boundingClientRect: { top: 1, height: 50 }, rootBounds: { top: 0 } }]);
process.stdout.write(JSON.stringify({
  rows: list.kids.length, filledId: filled.dataset.id, filledBuilt: !filled.classList.contains('row-shell'),
  numbered: filled.attrs.n, stillShell: list.kids[3].classList.contains('row-shell'), off: io.off,
}));
""")
    assert out["rows"] == 10 and out["filledId"] == "10" and out["filledBuilt"] is True
    assert out["numbered"] == 9, "the second add numbers its rows on from the first"
    assert out["stillShell"] is True and out["off"] is True


def test_a_table_body_gets_row_shells_of_its_own_tag():
    """L491: the Timeline table windows its rows, and a `<li>` in a `<tbody>` is not a row."""
    out = _run("""
const { items, list, win } = make(300, { shell: 'tr' });
win.add(list, items, (item, i) => i < 40);
process.stdout.write(JSON.stringify({ tags: [...new Set(shells(list).map((k) => k.tag))], shells: shells(list).length, built: built.length }));
""")
    assert out == {"tags": ["tr"], "shells": 260, "built": 40}


def test_the_timeline_table_paints_through_the_window():
    """L491: `paintTimelineTable` adds its sorted rows to a window, not every row built."""
    js = frontend_text("timeline.js")
    paint = js[js.index("function paintTimelineTable(") :]
    paint = paint[: paint.index("\n}\n")]
    assert "win.add($(\"timeline-table-body\")" in paint or "win.add(body" in paint
    assert "fragment.appendChild(timelineTableRow(row))" not in paint
    assert 'shell: table ? "tr"' in js[js.index("function newTimelineWindow(") :][:1200]
