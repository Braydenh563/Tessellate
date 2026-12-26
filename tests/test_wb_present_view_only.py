"""Source text: hover and presses are only seen in a running browser; the behaviour is measured by
/tmp sweeps named in CHANGELOG (lane V), so this pins the rules and code that make it.

Presenting a board is a view (the owner, 2026-12-13: "when in present mode on the boards, the
drag buttons and the hover anchor points on the edges still show. maybe on hover a soft border can
show to help draw attention or smth which can be togglable"). One state, `.wb-presenting` on the
board's host, hides every editing affordance and stops every editing press and key; a soft ring
follows the item under the pointer or the Tab key, toggled by O or the bar's button, kept."""

from __future__ import annotations

import re
from pathlib import Path

from tests._help_text import help_chat_text, help_more_text

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/whiteboard-present.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8").replace(":is(.wb-presenting, .wb-viewing)", ".wb-presenting")  # a board open to look at shares the slide's rules
HTML = (ROOT / "frontend/index.html").read_text(encoding="utf-8")


def _rule_with(selector_part: str) -> tuple[str, str]:
    for match in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", CSS):
        if selector_part in match.group(1) + "{":
            return match.group(1), match.group(2)
    raise AssertionError(selector_part)


def test_one_state_hides_every_editing_affordance_on_every_kind():
    selectors, body = _rule_with(".wb-presenting #wb-overlay-layer")
    assert "display: none;" in body
    for part in (
        "#wb-overlay-layer",  # anchor dots, a link's end handles, snap guides
        "#wb-clone-grips",
        ".wb-object-grip",  # the six-dot tab on a sticky and a text box
        ".wb-resize-handle",
        ".wb-rotate-handle",
        ".wb-map-resize-grip",
        ".wb-map-plus-layer",
        ".wb-map-edge-handle",
        ".wb-sketch-handle-group",  # shapes and ink
        ".wb-multi-handle-group",
        ".wb-sketch-selection-box",
        ".wb-marquee",
        ".wb-lasso",
        ".wb-table-grip",
        ".wb-crop-grip",
    ):
        assert f"#library-view-whiteboard.wb-presenting {part}" in selectors, part


def test_presses_on_the_slide_are_stopped_by_one_capture_gate_on_the_host():
    """Source-text: the gate must sit on the host in capture so no per-handler check is needed; measured live: presses select 0, marquee 0, menus 0."""
    assert re.search(r'const WB_VIEW_ONLY_EVENTS = \[[^\]]*"pointerdown"[^\]]*"dblclick"[^\]]*"contextmenu"', JS)
    gate = JS[JS.index("function wbViewOnlyGate"):]
    gate = gate[: gate.index("\n  }\n")]
    assert 'classList.contains("wb-presenting")' in gate
    assert '.closest?.(".whiteboard-container")' in gate  # the bar and its menus keep their own presses
    assert "event.stopPropagation()" in gate and "event.preventDefault()" in gate
    #: The passive lint (test_wheel_touch_passive) needs an options object for touchstart; capture is unchanged.
    assert "addEventListener(type, wbViewOnlyGate, { capture: true," in JS


def test_the_board_edit_keys_do_nothing_while_presenting():
    """Source-text: key routing needs a full board session; measured live: Ctrl+A selects 0."""
    assert re.search(r'const WB_VIEW_ONLY_KEYS = new Set\(\[[^\]]*"a"[^\]]*"z"', JS)
    keys = JS[JS.index('window.addEventListener("keydown", (event) => {\n    if (!wbPresent) return;'):]
    keys = keys[: keys.index("if (event.target.closest?.(\".value-field")]  # the first key left to a control
    assert "WB_VIEW_ONLY_KEYS.has(event.key.toLowerCase())" in keys


def test_a_soft_ring_follows_the_pointer_and_the_tab_key_toggled_and_kept():
    """Source-text: hover and prefs need a browser; measured live: opacity 1 on, 0 off, radius-md, 0s under reduced motion."""
    # The switch is a row of the bar's menu (1222: eight icons nobody could tell apart), with its key and its state in words.
    assert 'label: `Outline what I point at: ${wbPresentRingOn() ? "on" : "off"}`, keys: "O"' in JS
    assert "wbLaser.menu();" in JS[JS.index("function wbPresentRingToggle") :][:300], "the row follows the O key"
    assert 'const WB_PRESENT_RING_KEY = "wb-present-ring"' in JS
    assert 'prefs.get(WB_PRESENT_RING_KEY, "1") === "1"' in JS  # on unless turned off
    assert "o: wbPresentRingToggle" in JS and "letters[event.key.toLowerCase()]()" in JS  # the letters table (54559259)
    assert 'event.key === "Tab"' in JS and "wbPresentRingWalk(" in JS
    assert "wbAnnounce(" in JS[JS.index("function wbPresentRingWalk"):]
    _, ring = _rule_with(".wb-present-ring {")
    assert "border-radius: var(--radius-md);" in ring and "pointer-events: none;" in ring
    assert "var(--accent)" in ring and "#" not in ring  # tokens only
    # Reduced motion through the switch: `--ui-fast` is 0s under it (test_motion_tokens).
    assert "transition: opacity var(--ui-fast) var(--ease-out);" in ring


def test_help_names_the_ring_and_the_view_only_slide():
    text = help_chat_text() + help_more_text()
    assert "O turns the outline" in text
    assert "nothing on the slide can be moved" in text
