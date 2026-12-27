"""Source text: one rule (no gesture reads a raw touch event) is only reachable by a real finger.

Mind maps by finger: where a gesture's pointer is, and what follows from it."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_point_of_a_finger_gesture_is_the_finger() -> None:
    """A d3 drag event from a finger wraps a TouchEvent, which has no clientX (two phone
    topics could not be linked: "non-finite" from d3.pointer). The mouse event is itself."""
    source = (JS / "whiteboard-drag.js").read_text(encoding="utf-8")
    helper = re.search(r"  function wbEventPoint\(event\) \{.*?\n  \}\n", source, re.S)
    assert helper, "wbEventPoint is gone"
    script = helper.group(0) + r"""
const finger = { clientX: 12, clientY: 34 };
const ended = { sourceEvent: { sourceEvent: { changedTouches: [finger], touches: [] } } };
const moving = { sourceEvent: { changedTouches: [finger], touches: [finger] } };
const mouse = { sourceEvent: { clientX: 5, clientY: 6 } };
console.log(JSON.stringify([wbEventPoint(ended), wbEventPoint(moving), wbEventPoint(mouse)].map((p) => [p.clientX, p.clientY])));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "[[12,34],[12,34],[5,6]]", run.stderr


def test_no_board_gesture_reads_a_raw_touch_event() -> None:
    """Source text: the fault is a read that only a real finger reaches, so what is pinned is
    that every gesture reads its point through `wbEventPoint`, not the event itself."""
    raw = re.compile(r"d3\.pointer\(event\b|sourceEvent\.(client|page)[XY]|const source = event\.sourceEvent;")
    hits = [
        f"{path.name}:{number}"
        for path in sorted(JS.glob("whiteboard*.js"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if raw.search(line)
    ]
    assert not hits, hits


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_tap_on_one_then_another_names_the_two_to_join() -> None:
    """The first tap with a link tool held is remembered; the second, on something else, hands it
    back. The same thing again lets go, and so does another tool."""
    source = (JS / "whiteboard-drag.js").read_text(encoding="utf-8")
    block = re.search(r"  let wbLinkFirst = null;.*?\n  function dragStart", source, re.S)
    assert block, "wbLinkTap is gone"
    script = "const window = { currentTool: 'link-straight', currentBoardId: 1 };\n"
    script += "const announce = () => {}, matchMedia = () => ({ matches: true });\n"
    script += block.group(0).removesuffix("  function dragStart")
    script += r"""
const el = () => ({ isConnected: true, classList: { add() {}, remove() {} } });
const a = {}, b = {}, out = [];
const tap = (d) => { const got = wbLinkTap(d, "object", el()); out.push(got ? got.item === a : null); };
tap(a); tap(b); tap(a); tap(a); tap(b); window.currentTool = "link-curved"; tap(a);
console.log(JSON.stringify(out));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "[null,true,null,null,null,null]", run.stderr


def test_a_fingers_resize_grip_hangs_clear_of_the_words() -> None:
    """Centred on the corner, its 44px covered 63% of a topic's words at the fitted zoom: the
    box hangs below the corner (a full target of it) and scales from its top."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = re.search(r"  \.wb-map-resize-grip \{\n    width: var\(--target-min\);.*?\n  \}\n", css, re.S)
    assert block
    assert "calc(var(--target-min) * -1) auto" in block.group(0)
    assert "transform-origin: 50% 0;" in block.group(0)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_strip_clears_the_topics_own_buttons() -> None:
    """A new topic's link button sat under the style strip (784 px of it at 100%)."""
    source = (JS / "whiteboard-bar.js").read_text(encoding="utf-8")
    fn = re.search(r"  function wbMapStripClearOfHandle\(.*?\n  \}\n", source, re.S)
    assert fn
    script = fn.group(0) + r"""
const rect = (left, top, width, height) => ({ left, top, right: left + width, bottom: top + height, width, height });
const el = (r, buttons = []) => ({ getBoundingClientRect: () => r, querySelectorAll: () => buttons });
const WB_PHONE = { matches: false };
const own = el(rect(500, 300, 80, 30), [el(rect(470, 340, 28, 28))]);
const wbInstances = { query: (s) => (s.includes("edge") ? null : own), container: () => ({ querySelectorAll: () => [] }) };
const at = { left: 400, y: 338, w: 420, h: 38, hostRect: rect(0, 0, 1440, 900), gapBelow: 8, bottom: 330, minY: 60, maxY: 850, held: null };
const [x, y] = wbMapStripClearOfHandle({ id: 1 }, at);
console.log(x < 498 && x + 420 > 470 && y < 368 && y + 38 > 340 ? "covered" : "clear");
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "clear", run.stderr + run.stdout


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_link_between_two_main_branches_goes_over_the_centre() -> None:
    """Level branches on both sides of the centre: the straight link ran behind its box, unseen."""
    radial = (JS / "whiteboard-map-radial.js").read_text(encoding="utf-8")
    notes = (JS / "whiteboard-map-notes.js").read_text(encoding="utf-8")
    cubic = re.search(r"  function wbMapCubicAt\(.*?\n  \}\n", notes, re.S)
    fns = [re.search(rf"^wbMapCrossLinkLook\.{name} = function.*?\n\}};\n", radial, re.S | re.M) for name in ("overCentre", "bow", "through")]
    assert cubic and all(fns)
    script = "const wbMapCrossLinkLook = {};\nconst wbMapNodeSize = (o) => ({ w: o.w, h: o.h });\n" + cubic.group(0)
    script += "".join(f.group(0) for f in fns) + r"""
const root = { x: 0, y: 0, w: 260, h: 60 }, a = { x: 320, y: 9, w: 120, h: 42 }, b = { x: -200, y: 9, w: 120, h: 42 };
const line = "M320 30C130 30 130 30 -80 30";
const got = wbMapCrossLinkLook.overCentre(a, b, { roots: [root] }, line);
const boxes = [{ l: 0, r: 260, t: 0, b: 60 }];
console.log(got && wbMapCrossLinkLook.through(got, boxes, false, 100), wbMapCrossLinkLook.overCentre(a, root, { roots: [root] }, line));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "0 null", run.stderr + run.stdout


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_untitled_map_takes_its_centre_topics_words() -> None:
    """A topic renamed later (the new map's first editor left without typing) kept "Untitled map 1".
    A map the person named keeps its own name, and so does any topic but the centre."""
    source = (JS / "whiteboard-map-node.js").read_text(encoding="utf-8")
    fn = re.search(r"^wbBuildMapNode\.nameMap = async function.*?\n\};\n", source, re.S | re.M)
    assert fn
    script = r"""
const wbBuildMapNode = {}, window = { currentBoardId: 7 }, WB_MAP_NEW_TOPIC = "New topic";
let title, sent = [];
const wbBoardTitleForExport = () => title;
const wbMapIndex = () => ({ roots: [{ id: 1 }] });
const apiJson = async (u, o) => (sent.push(JSON.parse(o.body).title), { title: JSON.parse(o.body).title });
const refreshBoardList = async () => {}, wbBoardPutStep = () => {}, offerWikiRename = () => {};
""" + fn.group(0) + r"""
(async () => {
  for (const [was, id, words] of [["Untitled map 1", 1, "Holiday\nplans"], ["My trip", 1, "Other"], ["Untitled map", 2, "Leaf"], ["Untitled map 2", 1, "New topic"]]) {
    title = was;
    await wbBuildMapNode.nameMap({ id, data: { content: words } });
  }
  console.log(JSON.stringify(sent));
})();
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == '["Holiday plans"]', run.stderr + run.stdout


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_phone_opens_a_two_sided_map_with_every_main_branch_across() -> None:
    """At 0.75 a map that grows both ways (made on a desk) had its main branches cut off at
    both edges of a phone. The scale shows centre and mains across, never below 0.6."""
    source = (JS / "whiteboard-groups.js").read_text(encoding="utf-8")
    helper = re.search(r"  function wbMapPhoneOpenScale\(root, free, scales\) \{.*?\n  \}\n", source, re.S)
    assert helper, "wbMapPhoneOpenScale is gone"
    script = r"""
let boxes = {};
const wbMapIndex = () => ({ nodes: [{ id: 2, parent_id: 1 }, { id: 3, parent_id: 1 }, { id: 4, parent_id: 2 }] });
const wbItemBBox = (_, o) => boxes[o.id];
""" + helper.group(0) + r"""
const at = (width) => {
  const span = (a, b) => ({ minX: a, maxX: b });
  boxes = { 1: span(0, 200), 2: span(200, width / 2 + 100), 3: span(100 - width / 2, 0), 4: span(0, 5000) };
  return +wbMapPhoneOpenScale({ id: 1 }, { left: 0, right: 372 }, { open: 0.75 }).toFixed(2);
};
console.log(JSON.stringify([at(400), at(560), at(2000)]));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "[0.75,0.65,0.6]", run.stderr


def test_a_new_map_on_a_phone_is_not_told_about_keys() -> None:
    """Source text: the notice is words only a finger's media query picks. On a phone it told
    of Tab and Enter and covered a third of the map."""
    boards = (JS / "whiteboard-boards.js").read_text(encoding="utf-8")
    touch = re.search(r'if \(window\.matchMedia\?\.\("\(pointer: coarse\)"\)\.matches\) \{\s*toast\(`([^`]*)`', boards)
    assert touch and "Tap +" in touch.group(1)
    assert not re.search(r"\b(Tab|Enter)\b", touch.group(1))


def test_a_narrow_phone_can_reach_the_whole_topic_bar() -> None:
    """Source text: a centred row wider than its pill loses its first button off the left, and at
    360 the topic bar is wider than the screen."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = css[css.index("ran past the pill: 2px at 390") :][:200]
    assert "justify-content: safe center;" in block and "overflow-x: auto;" in block


def test_the_format_bar_leaves_with_the_topic_editor() -> None:
    """Source text: a closed editor's words stay selected, so the bar stood over the board, and
    on a phone over whatever tab came next."""
    source = (JS / "whiteboard-textedit.js").read_text(encoding="utf-8")
    body = source[source.index("function wbDetachEditorMenu(el)") :].split("delete el.wbEditorSurface", 1)[0]
    assert "selectionBarState.textarea === el.wbEditorSurface) selectionBarHide();" in body
