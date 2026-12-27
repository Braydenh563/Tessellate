"""Source text: what it saves is a browser trace, which no unit test can take.

While the wheel turns a long list, the pointer rests on a shield, not on the rows sliding under it.

Each notch put another row under a still pointer, with its hover look, its actions' fade and a new hit test: 20
notches over notes already built (3,000 notes, 4x CPU) were 2,315 ms of main-thread work, 641 with the shield.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._js_run import run

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/wheel-shield.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/wheel-shield-lazy.css").read_text(encoding="utf-8")
FORMS = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")

STANDS = """
let now = 0, height = 5000, timer = null, frame = null;
const performance = { now: () => now }, innerHeight = 900, on = {};
const setTimeout = (f, ms) => ((timer = { f, at: now + ms }), 1), clearTimeout = () => (timer = null);
const afterFrames = (f) => (frame = f);
const card = {
  dataset: {},
  get offsetHeight() { return height; },
  removeAttribute() { delete this.dataset.wheelShield; },
  contains: (e) => e === card || e === button,
};
const clicks = [];
const button = { closest: () => button, focus: () => clicks.push("focus"), click: () => clicks.push("click") };
const column = {
  nodeType: 1,
  contains: () => true,
  querySelectorAll: () => [card],
};
const document = { addEventListener: (type, f) => (on[type] = f), elementFromPoint: () => button };
const wheel = (more) => on.wheel({ ctrlKey: false, buttons: 0, ...more });
const scroll = () => on.scroll({ target: column });
const rest = (ms) => { now += ms; if (timer && timer.at <= now) { const { f } = timer; timer = null; f(); } };
const paint = () => { const f = frame; frame = null; f?.(); };
"""


def test_a_wheel_scroll_raises_it_and_a_rest_takes_it_down():
    body = """
    const seen = [];
    const say = () => seen.push(card.dataset.wheelShield ?? null);
    scroll(); say();                         // no wheel: a jump from script
    wheel(); scroll(); say();
    rest(119); say(); rest(1); say(); paint(); say();
    return seen;"""
    assert run(JS, STANDS, body) == [None, "", "", "", None]


def test_a_page_with_long_frames_keeps_it_between_two_scroll_events():
    # At 4x CPU a frame is longer than the rest: the timer ran out before the next scroll event and every notch hovered again.
    body = "wheel(); scroll(); rest(300); scroll(); paint(); return card.dataset.wheelShield ?? null;"
    assert run(JS, STANDS, body) == ""


def test_a_short_list_and_a_zoom_have_none():
    assert run(JS, STANDS, "height = 1500; wheel(); scroll(); return card.dataset.wheelShield ?? null;") is None
    assert run(JS, STANDS, "wheel({ ctrlKey: true }); scroll(); return card.dataset.wheelShield ?? null;") is None


def test_a_press_while_it_is_up_still_presses_what_is_seen_there():
    body = """
    wheel(); scroll();
    on.pointerdown({ target: card });
    const after = card.dataset.wheelShield ?? null;
    on.click({ isTrusted: true, target: card, clientX: 1, clientY: 1, stopPropagation() {} });
    on.click({ isTrusted: true, target: card, clientX: 1, clientY: 1, stopPropagation() {} });
    return [after, clicks];"""
    assert run(JS, STANDS, body) == [None, ["focus", "click"]]


def test_it_takes_no_room():
    rest = re.search(r"\[data-wheel-shield\]::after \{([^}]*)\}", CSS).group(1)
    height, margin = (re.search(rf"\b{name}: (-?)(\w+);", rest) for name in ("height", "margin-top"))
    assert height.group(2) == margin.group(2) and margin.group(1) == "-"
    assert "position: sticky" in rest
    assert "(hover: hover)" in CSS


def test_it_is_fetched_by_the_first_wheel():
    lazy = (ROOT / "frontend/js/lazy-entries.js").read_text(encoding="utf-8")
    assert re.search(r'"wheel", \(\) => ensureModule\("wheelShield"\), \{ once: true', lazy)


def test_a_card_s_hit_areas_wait_for_the_mouse_and_never_for_a_finger():
    """About 20 positioned boxes to a card, walked by every frame of a scroll for the 40 cards built."""
    block = FORMS[FORMS.index("A note's hit areas are there once a mouse is on its card") :].split("\n}\n")[0]
    assert "@media (hover: hover) and (pointer: fine)" in block
    for part in (".chip", ".suggested-tag-take", ".entry-more"):
        assert f"#entry-list > li:not(:hover, :focus-within) {part}," in block or f"#entry-list > li:not(:hover, :focus-within) {part} {{" in block
        assert f"#entry-list > li:not(:hover, :focus-within) {part}::after" in block
