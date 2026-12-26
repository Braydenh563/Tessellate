"""The companion never rests over a chat message (L-general-8510).

Only the latest message was kept clear, so it hung from the top bar over the
answer above (measured at 1280 by 800: 64 by 87px of an answer covered). Every
message seen in the pane is kept clear now, clipped to the pane, so a message
scrolled under a bar stops counting where it stops being seen."""

from __future__ import annotations

import json
import subprocess

from tests._app_js import frontend_text

AV = frontend_text("avatars.js")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 3]


def _boxes(rects: list[dict], pane: dict) -> list[dict]:
    script = f"""
const rects = {json.dumps(rects)}, pane = {json.dumps(pane)};
const msgs = rects.map((r) => ({{ r }}));
const document = {{
  querySelectorAll: () => msgs,
  querySelector: (sel) => (sel === "#chat-messages" ? {{ r: pane }} : null),
}};
const nameMarkBuddyShown = (el) => (el && el.r.bottom > 0 && el.r.top < 800 ? el.r : null);
{_fn("nameMarkBuddyMessages")}
process.stdout.write(JSON.stringify(nameMarkBuddyMessages()));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _box(top: int, bottom: int) -> dict:
    return {"left": 300, "right": 900, "top": top, "bottom": bottom}


def test_every_message_seen_is_kept_clear_and_cut_to_the_pane() -> None:
    rows = [_box(-600, -300), _box(-200, 120), _box(140, 300), _box(320, 500), _box(520, 900), _box(920, 1000)]
    assert _boxes(rows, _box(60, 700)) == [_box(520, 700), _box(320, 500), _box(140, 300), _box(60, 120)]


def test_the_chat_obstacles_take_them() -> None:
    assert "boxes.push(...nameMarkBuddyMessages())" in _fn("nameMarkBuddyObstacles")


def test_a_peek_with_nowhere_clear_sinks_by_what_it_covers() -> None:
    # The phone's Chat: the eyes reached 7px over Send with no clear place.
    script = f"""
const nmb = {{ sink: 0 }}, NMB_SEAT = 72, NMB_SINK_MAX = 20;
let boxes = [];
const nameMarkBuddyShape = (x, y) => [{{ left: x + 8, top: y + 36, right: x + 56, bottom: y + 72 }}];
const nameMarkBuddyObstacles = () => boxes;
const nameMarkBuddyTab = () => "chat";
let written = 0;
const buddy = {{ querySelector: () => ({{ style: {{ setProperty: (_, v) => {{ written = parseInt(v); }} }} }}) }};
{_fn("nameMarkBuddySink")}
const spot = {{ x: 314, y: 714, pose: "sit", legs: "peek" }};
const send = {{ left: 309, right: 368, top: 713, bottom: 757 }}, far = {{ left: 0, right: 100, top: 700, bottom: 780 }};
const tall = {{ left: 309, right: 368, top: 600, bottom: 800 }}, bar = {{ left: 312, right: 390, top: 787, bottom: 844 }};
process.stdout.write(JSON.stringify([[send], [far, bar], [tall]].map((b) => ((boxes = b), (written = 0), (nmb.sink = 0), nameMarkBuddySink(buddy, spot), written))));
"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [7, 0, 20]


def test_a_large_figure_is_kept_whole_in_the_window() -> None:
    # Size 1.6 dropped in a corner: 22px of the head was past the left edge.
    script = f"""
const nameMarkBuddyScaleSaved = () => 1;
const NMB_W = 64, NMB_H = 92, NMB_SEAT = 72, innerWidth = 1280, innerHeight = 800;
{_fn("nameMarkBuddyInWindow")}
const at = (x, y, scale, pose = "stand", legs = "") => nameMarkBuddyInWindow({{ x, y, pose, legs, fit: scale }});
process.stdout.write(JSON.stringify([at(0, 0, 1), at(1280, 800, 1), at(0, 0, 1.6), at(1280, 0, 1.6, "hang"), at(10, 760, 1, "sit", "peek")]));
"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [[0, 0], [1216, 708], [24, 44], [1192, 0], [10, 760]]
