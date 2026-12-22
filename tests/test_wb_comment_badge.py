"""Source text: the wiring (who calls the placement, names, events) has no DOM to run in.

The board's marks sit on their own object (L-general-3291).

The owner: "bit hard to tell which object the comment is attached to". The
count was drawn up and right of the corner at screen size: 5.7px clear of its
own card at every zoom, and at 55% on the frame above it. The pure geometry
between `MARK-PLACE-BEGIN` and `-END` in whiteboard-marks.js runs here in
node; the rest is the wiring round it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
COMMENTS = (ROOT / "frontend" / "js" / "whiteboard-comments.js").read_text(encoding="utf-8")
MARKS = (ROOT / "frontend" / "js" / "whiteboard-marks.js").read_text(encoding="utf-8")
LOCKS = (ROOT / "frontend" / "js" / "whiteboard-locks.js").read_text(encoding="utf-8")
BOARD = frontend_text("whiteboard.js")
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


DRIVER = r"""
const results = [];
const check = (name, ok, detail) => results.push({ name, ok: Boolean(ok), detail: JSON.stringify(detail ?? '') });
const PILL = [36, 22];
const shape = (w, h, turn = 0, more = {}) => ({ cx: 500, cy: 300, w, h, a: (turn * Math.PI) / 180, ...more });
// A screen point back in the shape's own frame, in board units from its centre.
const local = (s, x, y) => [(x - s.cx) * Math.cos(s.a) + (y - s.cy) * Math.sin(s.a), -(x - s.cx) * Math.sin(s.a) + (y - s.cy) * Math.cos(s.a)];
// The four corners of the drawn mark, in screen px past the shape's own edge (0 or less: inside).
const spill = (s, k, m) => {
  const [mw, mh] = m.dot ? [m.dot, m.dot] : PILL;
  let worst = -Infinity;
  for (const dx of [-mw / 2, mw / 2]) for (const dy of [-mh / 2, mh / 2]) {
    const [u, v] = local(s, m.x + dx / k, m.y + dy / k);
    worst = Math.max(worst, (Math.abs(u) - s.w / 2) * k, (Math.abs(v) - s.h / 2) * k);
  }
  return worst;
};

for (const k of [0.1, 0.55, 1, 4]) {
  for (const [name, s] of [['card', shape(220, 150)], ['frame', shape(300, 200)], ['turned', shape(180, 100, 30)], ['small', shape(60, 40)]]) {
    const m = wbMarkPlace(s, k, PILL);
    const [u, v] = local(s, m.x, m.y);
    check(`${name} at ${k}: the mark's middle is on its object`, Math.abs(u) <= s.w / 2 + 1e-6 && Math.abs(v) <= s.h / 2 + 1e-6, [u, v]);
    // A dot over an object smaller than itself has to stick out; it sticks out all round.
    const room = Math.min(s.w, s.h) * k >= (m.dot || 0) + 4;
    if (room) check(`${name} at ${k}: the mark is wholly inside`, spill(s, k, m) <= 0.01, spill(s, k, m));
    check(`${name} at ${k}: it is at its own top right corner`, u >= -1e-6 && v <= 1e-6, [u, v]);
  }
}

// Big on screen: the counted pill, its right edge 6px in from the corner, clear of the resize grip.
const big = wbMarkPlace(shape(220, 150), 1, PILL);
check('a big object keeps the number', !big.dot, big);
check('six pixels in from the corner', Math.abs((500 + 110) - (big.x + 18) - 6) < 0.01 && Math.abs((big.y - 11) - (300 - 75) - 6) < 0.01, big);
// Small on screen: a dot, never bigger than 10 or smaller than 6; its press area under half the object's short side, none under 24px.
for (const [w, h, k, want] of [[220, 150, 0.1, 8], [220, 150, 0.55, 0], [60, 40, 0.1, 6], [60, 40, 1, 10], [400, 40, 1, 10]]) {
  const m = wbMarkPlace(shape(w, h), k, PILL);
  check(`dot of ${w}x${h} at ${k}`, (m.dot || 0) === want, m.dot);
  const side = Math.min(w, h) * k;
  if (m.dot) check(`press area of ${w}x${h} at ${k}`, side < 24 ? m.hit === 0 : m.hit >= m.dot && m.hit <= 24 && m.hit < side / 2, m.hit);
}
// A lock at the corner: the count stands to its left, both inside.
const beside = wbMarkPlace(shape(220, 150), 1, PILL, { used: 26 });
check('the count leaves the corner to the lock', Math.abs(big.x - beside.x - 26) < 0.01, [big.x, beside.x]);
// The link mark's corner is the bottom left: words start at the top left.
const link = wbMarkPlace(shape(220, 150), 1, [20, 20], { sx: -1, sy: -1 });
check('the link mark is inside the bottom left', link.x < 500 && link.y > 300 && link.x - 10 >= 390 && link.y + 10 <= 375, link);
// A drawing: its corner is a point on the ink, not the box round it.
const circle = shape(200, 200, 0, { ink: { x: 500 + 70.7, y: 300 - 70.7 }, closed: true });
const onCircle = wbMarkPlace(circle, 1, PILL);
for (const [dx, dy] of [[18, -11], [18, 11], [-18, -11], [-18, 11]]) {
  check('the count is inside a circle', Math.hypot(onCircle.x + dx - 500, onCircle.y + dy - 300) <= 100.5, [onCircle, dx, dy]);
}
const stroke = shape(200, 120, 0, { ink: { x: 600, y: 240 }, closed: false });
const onLine = wbMarkPlace(stroke, 1, PILL);
check('a line wears it on its end', onLine.x === 600 && onLine.y === 240, onLine);
// A map topic is short and full of words: the count straddles its top edge, half on the topic.
const topic = wbMarkPlace(shape(150, 36), 1, PILL, { straddle: true });
check('a topic keeps its number on the edge', !topic.dot && Math.abs(topic.y - (300 - 18)) < 0.01 && topic.x + 18 <= 575, topic);
// Which point is under another item (a corner that another object covers is not used).
check('a point inside a turned box', wbMarkCovers(shape(100, 20, 90), 500, 340) && !wbMarkCovers(shape(100, 20, 90), 540, 300), '');

console.log(JSON.stringify(results));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_mark_sits_on_its_own_object_at_every_zoom(tmp_path: Path) -> None:
    start = MARKS.index("MARK-PLACE-BEGIN")
    pure = MARKS[MARKS.index("\n", start) : MARKS.index("//: MARK-PLACE-END")]
    script = tmp_path / "marks.js"
    script.write_text(pure + DRIVER, encoding="utf-8")
    run = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    failed = [r for r in json.loads(run.stdout) if not r["ok"]]
    assert not failed, failed[:8]


def test_all_three_marks_are_placed_by_the_one_rule() -> None:
    assert "wbPaintCommentMarks.pass(" in LOCKS, "the lock badge takes the shared placement"
    assert COMMENTS.count("pass.mark(") >= 2, "the comment and link marks take it too"
    for gone in ("pin.style.left = `${box.",):
        assert gone not in COMMENTS and gone not in LOCKS
    for rule in (".wb-comment-mark {", ".wb-link-mark {", ".wb-lock-mark {"):
        body = CSS[CSS.index("\n" + rule) :]
        body = body[: body.index("}")]
        assert "translate: -50% -50%" in body and "bottom:" not in body, rule
    #: The size changes with the zoom, so the marks are placed again when it settles.
    publish = BOARD[BOARD.index("function wbPublishInvZoom") :]
    assert "wbPaintCommentMarks?.zoomed?.();" in publish[: publish.index("\n}\n")]
    #: An embed's marks are its own: a page-wide id sent one board's marks into another.
    assert 'getElementById("wb-comment-marks")' not in COMMENTS
    assert 'getElementById("wb-lock-marks")' not in LOCKS


def test_a_badge_says_what_it_is_on_and_shows_it() -> None:
    assert "wbPaintCommentMarks.called(kind, item)" in COMMENTS
    assert "`${count} comment${count === 1 ? \"\" : \"s\"} on ${name}`" in COMMENTS
    #: A private note's title is never part of it.
    named = COMMENTS[COMMENTS.index("wbPaintCommentMarks.called = ") :]
    assert '"Private note"' in named[: named.index("\n  };")]
    for event in ("pointerenter", "pointerleave", "focus", "blur"):
        assert f'mark.addEventListener("{event}"' in COMMENTS, event
    assert "wb-comment-ring" in COMMENTS and ".wb-comment-ring {" in CSS
    bar = (ROOT / "frontend" / "js" / "whiteboard-bar.js").read_text(encoding="utf-8")
    assert "wbPaintCommentMarks?.selected?.();" in bar, "selecting an object marks its badge"
    assert ".wb-comment-mark.is-selected" in CSS


# What the independent audit of L-general-3291 found: a mark on another object, a
# mark that took its own object's press, marks on top of each other.
CHOICE = r"""
const results = [];
const check = (name, ok, detail) => results.push({ name, ok: Boolean(ok), detail: JSON.stringify(detail ?? '') });
const PILL = [36, 22];
// A shape by its top left corner, as the board stores one.
const at = (x, y, w, h, turn = 0) => ({ cx: x + w / 2, cy: y + h / 2, w, h, a: (turn * Math.PI) / 180 });
const lies = (s) => ({ points: wbMarkCorners(s), shape: s });
const clash = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
const within = (s, box) => box[0] >= s.cx - s.w / 2 - 0.5 && box[2] <= s.cx + s.w / 2 + 0.5 && box[1] >= s.cy - s.h / 2 - 0.5 && box[3] <= s.cy + s.h / 2 + 0.5;
const spot = (s, k, opts = {}) => wbMarkSpot(s, k, PILL, { dots: true, ...opts });

const mine = at(0, 0, 150, 100);
// The whole mark is asked, not its middle: a cover 10px into a 36px pill, and a filled box over the corner.
for (const [name, cover] of [['a third over the corner', at(134, -30, 150, 60)], ['a box over the corner', at(80, -20, 140, 80)]]) {
  const m = spot(mine, 1, { over: [lies(cover)] });
  const box = wbMarkBox(m, 1);
  check(`${name}: the mark is clear of it`, !m.covered && !wbMarkMeets(wbMarkCorners(cover), box), { m, box });
  check(`${name}: and still on its own item`, within(mine, box), box);
}
// Every corner under something: the part of the item in sight takes it.
const corners = [at(-20, -20, 60, 50), at(110, -20, 60, 50), at(-20, 70, 60, 50), at(110, 70, 60, 50)];
const middle = spot(mine, 1, { over: corners.map(lies) });
check('no free corner: the visible part', !middle.covered && corners.every((c) => !wbMarkMeets(wbMarkCorners(c), wbMarkBox(middle, 1))) && within(mine, wbMarkBox(middle, 1)), middle);
// Wholly under a bigger one: it goes out of sight with its item.
const buried = spot(at(40, 40, 150, 100), 1, { over: [lies(at(0, 0, 260, 200))] });
check('wholly under another item: covered', buried.covered, buried);

// The middle of an item is always the item's; a mark takes no more than a quarter of it, and none under 24px.
for (const k of [0.1, 0.15, 0.25, 0.4, 0.55, 1, 2, 4]) {
  for (const grip of [6, 12]) {
    for (const [w, h] of [[150, 100], [40, 30], [60, 150], [96, 44], [400, 40], [220, 150], [90, 40]]) {
      const s = at(0, 0, w, h);
      const m = spot(s, k, { grip });
      const side = Math.min(w, h) * k;
      const name = `${w}x${h} at ${k}, grip ${grip}`;
      if (side < 24) { check(`${name}: no pointer area`, m.hit === 0, m); continue; }
      const box = wbMarkBox(m, k);
      const inside = box[0] <= s.cx && box[2] >= s.cx && box[1] <= s.cy && box[3] >= s.cy;
      check(`${name}: the centre is the item's`, m.hit > 0 && !inside, { m, box });
      check(`${name}: a quarter at most`, (box[2] - box[0]) * (box[3] - box[1]) * k * k <= (w * h * k * k) / 4 + 0.5, box);
      check(`${name}: nothing of a neighbour`, within(s, box), box);
    }
  }
}

// Two items at one place: the lower one's mark stands beside the upper one's.
for (const k of [1, 0.4]) {
  const top = spot(mine, k);
  const second = spot(mine, k, { over: [lies(mine)], taken: [wbMarkBox(top, k)] });
  check(`twins at ${k}: both marks are reachable`, !second.covered && !clash(wbMarkBox(top, k), wbMarkBox(second, k)) && within(mine, wbMarkBox(second, k)), { top, second });
}
check('a twin under one with no mark is covered like any other', spot(mine, 1, { over: [lies(mine)] }).covered, '');
// The lock holds the corner: the count stands beside it.
const lock = wbMarkPlace(mine, 1, [24, 24]);
const count = spot(mine, 1, { taken: [wbMarkBox(lock, 1)] });
check('the count is clear of the lock', !clash(wbMarkBox(lock, 1), wbMarkBox(count, 1)), { lock, count });

// Tall and narrow with room for the number: a 150x60 sticky turned 90 degrees.
for (const grip of [6, 12]) {
  const turned = spot(at(0, 0, 60, 150), 1, { grip });
  check(`turned 90, grip ${grip}: the number fits`, !turned.dot, turned);
}
// A topic's words start 11 board units down: the mark reaches no further in.
for (const k of [0.55, 0.7, 1, 2]) {
  const m = wbMarkPlace(at(0, 0, 200, 44), k, PILL, { straddle: true });
  const reach = m.y * k + 11;
  check(`topic at ${k}: clear of the title`, !m.dot && reach <= 11 * k + 0.01 && reach > 0, reach);
}

// A line across two boxes: both ends are on a neighbour, so the mark moves along the ink.
const line = { ...at(0, 0, 400, 100), d: 'x', closed: false };
const ends = [at(-40, 60, 80, 80), at(360, -40, 80, 80)];
const inkAt = (x) => ({ x: x > 0 ? 400 : 0, y: x > 0 ? 0 : 100 });
const spare = [{ x: 300, y: 25 }, { x: 100, y: 75 }];
const along = spot(line, 1, { inkAt, spare, under: ends.map(lies) });
check('a line between two boxes: on its own ink, on neither box', ends.every((c) => !wbMarkMeets(wbMarkCorners(c), wbMarkBox(along, 1))) && spare.some((p) => p.x === along.x), along);

// A line is measured along: its mark takes a quarter of its length at most.
for (const [len, k] of [[150, 0.25], [150, 1], [400, 1], [150, 0.1]]) {
  const m = wbMarkPlace({ ...at(0, 0, len, 0), ink: { x: len, y: 0 }, closed: false }, k, PILL);
  check(`a line of ${len} at ${k}`, len * k < 24 ? m.hit === 0 : Math.min(m.pw, m.hit || m.pw) <= (len * k) / 4 + 0.5 || (!m.dot && m.pw <= (len * k) / 4), m);
}

// An arrow 140 by 70 is 156 long: the number, not a dot.
check('a slanted arrow is measured along itself', !wbMarkPlace({ ...at(0, 0, 140, 70), ink: { x: 140, y: 0 }, closed: false }, 1, PILL).dot, '');

console.log(JSON.stringify(results));
"""


def _run(driver: str, tmp_path: Path) -> list[dict]:
    start = MARKS.index("MARK-PLACE-BEGIN")
    pure = MARKS[MARKS.index("\n", start) : MARKS.index("//: MARK-PLACE-END")]
    script = tmp_path / "marks.js"
    script.write_text(pure + driver, encoding="utf-8")
    run = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return [r for r in json.loads(run.stdout) if not r["ok"]]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_mark_takes_nothing_that_is_not_its_own(tmp_path: Path) -> None:
    failed = _run(CHOICE, tmp_path)
    assert not failed, failed[:8]


def test_only_the_count_is_drawn_as_a_dot() -> None:
    #: A grey lock dot and a resolved thread's grey dot were the same mark (WCAG 1.4.1).
    for gone in (".wb-lock-mark.is-dot", ".wb-link-mark.is-dot"):
        assert gone not in CSS, gone
    assert "dots: true" in COMMENTS and "dots: true" not in LOCKS
    #: A filled drawing hides what is under it; an outline does not.
    assert "wbMarkFills(" in MARKS


def test_the_first_comment_is_outlined_before_it_is_posted() -> None:
    ring = COMMENTS[COMMENTS.index("wbPaintCommentMarks.ring = ") : COMMENTS.index("wbPaintCommentMarks.selected = ")]
    assert 'wbMarkHost(layer, "comment", true)' in ring
    #: And a repaint with no comment yet on the board leaves it there.
    assert 'wbMarkHost(layer, "comment", wanted.length || wbCommentState)' in COMMENTS


def test_a_link_mark_says_which_item_it_is_on() -> None:
    assert "`Open the link on ${wbPaintCommentMarks.called(kind, item)}: ${words}`" in COMMENTS
