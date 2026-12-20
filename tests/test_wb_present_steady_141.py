"""Source text: the sizer is a CSS rule and the hand-over a call order, which only layout in a browser shows (the sweep measured it); the focus and widest-caption logic run in node here.

The presentation bar holds still between pages (L-whiteboard-141).

The bar is centred and its page picker sized to the current page's title, so Previous and Next
moved under a presenter who clicked the same spot (Next at x 674, 778, 686, 760 across four
frames at 1440). And a focused Next that went dead on the last page dropped focus to the body.
The picker's words now keep the width of the widest page's caption, and focus moves to the
other arrow (or End) when the focused arrow is disabled.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")

FAKE = r"""
const focused = [];
const mk = (id, disabled) => ({ id, disabled, focus() { focused.push(id); } });
const words = { textContent: "", dataset: {} };
let els = {};
const document = {
  getElementById: (id) => els[id] || null,
  querySelector: () => words,
  createElement: () => ({ getContext: () => ({ font: "", measureText: (t) => ({ width: t.length }) }) }),
};
const getComputedStyle = () => ({ font: "14px x" });
const steps = (names) => names.map((n) => ({ title: () => n }));
function run(prevOff, nextOff, held, at, names) {
  focused.length = 0;
  els = { "wb-present-prev": mk("prev", prevOff), "wb-present-next": mk("next", nextOff), "wb-present-end": mk("end", false) };
  words.textContent = `of ${names.length} \u00b7 ${names[at]}`;
  wbPresentSteady(held && els[`wb-present-${held}`], at, steps(names));
  return { focused: focused.slice(), widest: words.dataset.widest };
}
"""


def _steady() -> str:
    text = frontend_text("whiteboard-gesture.js")
    match = re.search(r"^function wbPresentSteady\(.*?^}\n", text, re.MULTILINE | re.DOTALL)
    assert match, "wbPresentSteady is gone"
    return match.group(0)


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", FAKE + _steady() + script], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def test_focus_moves_to_a_live_control_when_its_arrow_goes_dead() -> None:
    out = _run(
        r"""
const names = ["A", "Team", "Risks"];
console.log(JSON.stringify({
  last: run(false, true, "next", 2, names).focused,
  first: run(true, false, "prev", 0, names).focused,
  only: run(true, true, "next", 0, ["A"]).focused,
  live: run(false, false, "next", 1, names).focused,
  elsewhere: run(false, true, null, 2, names).focused,
}));
"""
    )
    assert out == {"last": ["prev"], "first": ["next"], "only": ["end"], "live": [], "elsewhere": []}


def test_the_words_keep_the_widest_pages_caption() -> None:
    out = _run(
        r"""
const names = ["A", "Quarterly revenue and the plan", "Team"];
console.log(JSON.stringify([0, 1, 2].map((at) => run(false, false, null, at, names).widest)));
"""
    )
    assert out == ["of 3 \u00b7 Quarterly revenue and the plan"] * 3


def test_a_step_hands_the_focused_control_to_the_steady_pass() -> None:
    board = frontend_text("whiteboard-present.js")
    show = board[board.index("function wbPresentShow(index)") :]
    show = show[: show.index("\n}\n")]
    #: Read before the caption disables an arrow: a disabled button has already lost focus after it.
    assert show.index("const held = document.activeElement;") < show.index("wbPresentCaption(at, steps);")
    assert show.index("wbPresentCaption(at, steps);") < show.index("wbPresentSteady(held, at, steps);")


def test_the_widest_caption_sizes_the_words_without_being_shown() -> None:
    rule = re.search(r"\.wb-present-pick-title::after\s*\{([^}]*)\}", CSS)
    assert rule, "the sizer rule is gone"
    body = rule.group(1)
    assert "content: attr(data-widest)" in body and "height: 0" in body and "visibility: hidden" in body
