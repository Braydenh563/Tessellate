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
// Small on screen: a dot, never bigger than 10 or smaller than 6, its press area never over half the object past 24.
for (const [w, h, k, want] of [[220, 150, 0.1, 8], [220, 150, 0.55, 0], [60, 40, 0.1, 6], [60, 40, 1, 10], [400, 40, 1, 10]]) {
  const m = wbMarkPlace(shape(w, h), k, PILL);
  check(`dot of ${w}x${h} at ${k}`, (m.dot || 0) === want, m.dot);
  if (m.dot) check(`press area of ${w}x${h} at ${k}`, m.hit >= m.dot && m.hit <= 24 && m.hit <= Math.max(m.dot + 4, (Math.min(w, h) * k) / 2), m.hit);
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
