"""Source text: a forced-layout shape (the order of a write and a read) has no value to assert, and the node harness below covers the behaviour.

Lane PF: forced style and layout reads the owner's lag logs and lane LG named, held to the shape that fixed each.

L-general-539  atlas-flat.js `defaults`: 19 probe tags were appended and read one by one, 23 style recalcs (27ms at 4x CPU).
L-general-545  settings-panes.js `autoGrow`: a Chat arrival fitted the composer three times, each a write then a read.
L-general-546  avatars-place.js `nameMarkBuddySupported`: three `elementsFromPoint` stacks per Notes list redraw (8.3ms at 4x).

The browser numbers are in the CHANGELOG lines; the suite holds the shape, so a later edit that puts a read back between
two writes fails here.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _slice(source: str, start: str, end: str) -> str:
    i = source.index(start)
    return source[i : source.index(end, i)]


def test_flat_defaults_append_every_probe_before_the_first_style_read() -> None:
    body = _slice(_text("atlas-flat.js"), "atlasTailCalm.flat.defaults = () => {", "host.remove();")
    assert "probes.push([tag, el])" in body
    assert body.index("probes.push([tag, el])") < body.index("getComputedStyle(el)"), "the writes come before the first read"
    assert body.count("getComputedStyle(") == 1, "one read site, after the append loop"


def test_the_place_check_asks_the_chain_before_the_stack() -> None:
    body = _slice(_text("avatars-place.js"), "function nameMarkBuddySupported()", "  //: Asked again whenever the page under it may have changed")
    chain = body.index("el = nmb.under(px, py); el; el = el.parentElement")
    stack = body.index("document.elementsFromPoint(px, py)")
    assert chain < stack, "the topmost hit and its ancestors are tried first"
    assert body.count("elementsFromPoint(px, py)") == 1, "the stack is asked for only after a chain with no match"


def test_autogrow_has_a_no_write_path_for_an_unchanged_box() -> None:
    src = _text("settings-panes.js")
    grow = _slice(src, "function autoGrow(el) {", "\n}\n")
    assert "autoGrow.unchanged(el)" in grow
    assert grow.index("autoGrow.unchanged(el)") < grow.index('el.style.height = "auto"'), "the exit comes before the first write"
    assert "_autoGrownTrimmed = false" in grow
    assert "box._autoGrownTrimmed = true" in _slice(src, "function fitComposerToDock(box) {", "\n}\n")


HARNESS = r"""
const writes = [];
const consts = { AUTOGROW_MAX_PX: 480, AUTOGROW_MAX_VIEWPORT: 0.35, COMPOSER_DRAG_MAX_VIEWPORT: 0.7, MIN_COMPOSER_PX: 44, COMPOSER_FIT_PASSES: 4 };
const AUTOGROW_MAX_PX = 480, AUTOGROW_MAX_VIEWPORT = 0.35, COMPOSER_DRAG_MAX_VIEWPORT = 0.7, MIN_COMPOSER_PX = 44, COMPOSER_FIT_PASSES = 4;
const window = { innerHeight: 900 };
const getComputedStyle = () => ({ font: "16px x", minHeight: "44px" });
const document = { getElementById: () => null };
const style = { _h: "", get height() { return this._h; }, set height(v) { writes.push("h:" + v); this._h = v; }, overflowY: "" };
const el = {
  value: "", scrollHeight: 60, offsetWidth: 600, offsetParent: {}, checkVisibility: () => true, dataset: {}, style, id: "chat-input",
  classList: { contains: () => false },
};
%SRC%
const out = {};
autoGrow(el);
out.first = writes.splice(0);
autoGrow(el);
autoGrow(el);
out.unchanged = writes.splice(0);
el.value = "x\ny\nz";
el.scrollHeight = 120;
autoGrow(el);
out.typed = writes.splice(0);
el.dataset.maxPx = "200";
autoGrow(el);
out.dragged = writes.splice(0);
el._autoGrownTrimmed = true;
delete el.dataset.maxPx;
autoGrow(el);
out.trimmed = writes.splice(0);
window.innerHeight = 700;
autoGrow(el);
out.resized = writes.splice(0);
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_box_fitted_once_is_not_written_again_until_something_it_depends_on_changes(tmp_path: Path) -> None:
    src = _text("settings-panes.js")
    parts = [
        _slice(src, "function autoGrowLimit(el) {", "\n}\n") + "\n}\n",
        _slice(src, "function autoGrow(el) {", "\n}\n") + "\n}\n",
        _slice(src, "function autoGrowStillFits(el) {", "\n}\n") + "\n}\n",
        _slice(src, "autoGrow.unchanged = function autoGrowUnchanged(el) {", "\n};\n") + "\n};\n",
        _slice(src, "function autoGrowInputs(el) {", "\n}\n") + "\n}\n",
        _slice(src, "function fitComposerToDock(box) {", "\n}\n") + "\n}\n",
    ]
    script = tmp_path / "probe.js"
    script.write_text(HARNESS.replace("%SRC%", "\n".join(parts)), encoding="utf-8")
    done = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60, check=True)
    out = json.loads(done.stdout)
    assert out["first"], "the first fit writes the height"
    assert out["unchanged"] == [], "the same text, width, window and height is not written again"
    assert out["typed"], "a changed text takes the full path"
    assert out["dragged"], "a dragged height is an input"
    assert out["trimmed"], "a box the dock trimmed is fitted again, so it can grow back"
    assert out["resized"], "a window of another height is an input"


def test_the_face_scan_asks_the_stack_without_a_first_hit_that_is_always_the_figure() -> None:
    """L-general-546: five face points, each answered by the companion; the `elementFromPoint` before the stack was spent for nothing."""
    state = _text("avatars-state.js")
    body = state[state.index("    underFigure(px, py) {"):]
    body = body[: body.index("    },")]
    assert "document.elementsFromPoint(px, py)" in body and "elementFromPoint(" not in body.replace("elementsFromPoint(", "")
    place = _text("avatars-place.js")
    face = place[place.index("function nameMarkBuddyFaceControls("):]
    face = face[: face.index("\n  }\n")]
    assert "nmb.underFigure(px, py)" in face and "nmb.under(" not in face


def test_a_refit_over_a_control_places_before_it_writes_the_clamp() -> None:
    """L-general-544: the placement's control reads came after the clamp's write, inside the observer's callback."""
    act = _text("avatars-act.js")
    body = _slice(act, "function nameMarkBuddyRefit() {", "function nameMarkBuddyRefitClear(")
    over = body.index("if (over) {")
    assert over < body.index("nameMarkBuddyPut(buddy, x, y)")
    assert body.index("placeNameMarkBuddy(buddy, false, [x, y])", over) < body.index("nameMarkBuddyPut(buddy, px, py)", over)
