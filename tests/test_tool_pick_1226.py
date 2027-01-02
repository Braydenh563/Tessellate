"""Source text: what a selector makes the browser restyle shows only as time, and time is not asserted here.

A tool pick on a full board styles the tools, not every item (L-whiteboard-180).

Measured at 4x CPU on a 250-topic map before this: 177 to 196 ms a pick, in
three parts: `:has()` asked of the whole canvas view, `[data-current-tool]`
asked about every item, and the tool's inherited cursor written into each.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _selectors() -> list[str]:
    out = []
    for sheet in sorted(CSS_DIR.glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        out += [" ".join(sel.split()) for sel in re.findall(r"([^{};]+)\{", css)]
    return out


def test_no_has_rule_is_asked_of_the_whole_canvas_view() -> None:
    bad = [s for s in _selectors() if re.search(r"#(?:wb-canvas-view|whiteboard-container)[^\s>+~,]*:has\(", s)]
    assert not bad, bad


def test_no_rule_asks_the_tool_in_hand_about_every_item() -> None:
    """The attribute changes at each pick, so an item named with nothing but the
    attribute above it is styled at each pick. Hovered, selected and cued items
    are few, and are named by that state, not by being an item."""
    every = re.compile(r"\[data-current-tool[^\]]*\](?::not\([^)]*\))*\s+(?::is\([^)]*\)|\.(?:wb-object|wb-map-node|node-card|wb-map-text))$")
    bad = [part for s in _selectors() for part in re.split(r",(?![^()]*\))", s) if every.search(part.strip())]
    assert not bad, bad


def test_the_tools_classes_follow_the_tool_in_hand() -> None:
    body = frontend_text("whiteboard.js").split("function updateWbCursor() {", 1)[1][:900]
    assert 'classList.toggle("wb-tool-makes", tool !== "select" && tool !== "pan")' in body
    assert 'classList.toggle("wb-tool-links", tool.startsWith("link-"))' in body


def test_the_tools_cursor_stops_at_the_item_layers_unless_items_take_it() -> None:
    css = (CSS_DIR / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"#whiteboard-container:not\(\.wb-tool-makes\) > \.wb-html-layer,\s*\.wb-map-edges \{\s*cursor: default;", css)


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the function")
def test_a_zoom_brings_items_on_a_few_a_frame_and_all_of_them_in_the_end() -> None:
    """One zoom step out drew every item of its new ground in one frame. The
    held ones and the window's come first, the margin a few at a time, and a
    pan never leaves something the window shows for a later frame. The margin
    asks a zoom for no frame of its own: it is owed, and the settle brings it."""
    src = frontend_text("whiteboard.js")
    body = src[src.index("wbCullNow.step = ") : src.index("//: Whether a box lies outside the ground a cull drew")]
    script = """
const wbCullNow = () => {}; const wbItemTransform = () => "t";
%s
const make = (ranks) => ranks.map((rank) => {
  const el = { on: false, style: {}, classList: { remove: () => (el.on = true) } };
  return { rank, d: {}, el };
});
const frames = (ranks, zooming) => {
  let left = make(ranks); const out = []; let asked = 0;
  const frame = (zoom) => {
    wbCullNow.bring(left, zoom);
    out.push(left.filter((c) => c.el.on).map((c) => c.rank));
    left = left.filter((c) => !c.el.on);
  };
  do { frame(zooming); asked++; } while (wbCullNow.more && out.length < 50);
  const owed = wbCullNow.owed;
  while (wbCullNow.owed && out.length < 50) frame(false);
  return { out, left: left.length, asked, owed };
};
const n = (k, v) => Array(k).fill(v);
const all = [...n(30, 2), ...n(40, 1), 0];
console.log(JSON.stringify({ zoom: frames(all, true), pan: frames(all, false), few: frames(n(5, 2), true) }));
""" % body
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)
    zoom, pan, few = got["zoom"], got["pan"], got["few"]
    assert zoom["left"] == pan["left"] == few["left"] == 0
    assert sorted(zoom["out"][0]) == [0] + [1] * 20
    assert all(len(frame) <= 21 for frame in zoom["out"])
    assert sorted(pan["out"][0]) == [0] + [1] * 40, "a pan draws what the window shows at once"
    assert all(len(frame) <= 12 for frame in pan["out"][1:])
    assert len(few["out"]) == 1
    asked = [rank for frame in zoom["out"][: zoom["asked"]] for rank in frame]
    assert asked.count(1) == 40 and zoom["asked"] <= 4, "the zoom asks for frames only until the window is whole"
    assert zoom["owed"] and not few["owed"]
