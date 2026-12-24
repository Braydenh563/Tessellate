"""Source text: the driver's promises are about what its code may not contain (a selector from a caller, a click, a typed value), which no run can show absent.

The frame while the AI drives the screen (L-chat-990, DESIGN.md recipe).
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR
from tests._css_paths import CSS_DIR

DRIVER = (JS_DIR / "screen-driver.js").read_text(encoding="utf-8")
CODE = re.sub(r"^\s*//.*$", "", DRIVER, flags=re.M)
CSS = (CSS_DIR / "screen-driver-lazy.css").read_text(encoding="utf-8")


def test_the_driver_moves_and_points_and_does_nothing_else():
    """No click, no typed value, no dispatched event, and the only selector is the tab it checks exists."""
    for banned in (".click(", "dispatchEvent", ".value =", ".submit(", "innerHTML", "eval(", "execCommand", ".focus("):
        assert banned not in CODE, banned
    assert re.findall(r"querySelector(?:All)?\((.*?)\)\) return", CODE) == ['`[data-tab="${CSS.escape(step.tab)}"]`']
    assert CODE.count("querySelector") == 1 and "getElementById" not in CODE
    assert "await switchTab(step.tab)" in CODE and "revealFeature(step.reveal)" in CODE


def test_a_step_is_one_named_key_and_a_walk_is_six_at_most():
    assert "const KEY = /^[\\w:-]{1,60}$/;" in CODE
    assert ".length === 1" in CODE and ".filter(sound).slice(0, MOST)" in CODE and "const MOST = 6;" in CODE


def test_the_person_can_always_stop_it():
    """Their own input ends it (never the page's synthetic clicks), and the frame leaves in a finally."""
    assert 'const WATCHED = ["pointerdown", "keydown", "wheel", "touchstart"];' in CODE
    assert "if (!run || !event.isTrusted) return;" in CODE
    assert "capture: true" in CODE
    lasting = CODE[CODE.index("} finally {") :]
    for kept in ("removeEventListener", "ui.frame.remove();", "ui.bar.remove();"):
        assert kept in lasting[: lasting.index("const missing")], kept
    assert '"ph:stop Stop"' in CODE and "HANG_MS" in CODE
    assert 'bar.setAttribute("role", "status")' in CODE


def test_a_locked_app_is_not_driven_and_every_walk_is_logged():
    assert '$("lock-overlay")?.classList.contains("hidden")' in CODE
    assert 'api("/screen-acts/steps", { method: "POST", keepalive: true' in CODE
    #: Per step as it ends, so a page closed mid-walk still reports; walks queue, never share `run`.
    assert "while (run) {" in CODE and "pause(mine, STEP_MS)" in CODE


def test_the_frame_takes_no_press_and_sits_under_the_lock():
    frame = re.search(r"\.drive-frame \{(.*?)\n\}", CSS, re.S).group(1)
    assert "pointer-events: none" in frame and "inset: 0" in frame
    assert "z-index: calc(var(--layer-menu) + 1)" in frame
    bar = re.search(r"\.drive-bar \{(.*?)\n\}", CSS, re.S).group(1)
    assert "z-index: calc(var(--layer-menu) + 2)" in bar


def test_only_a_tool_result_starts_it():
    """One caller: the chat's `client.screen`. No other file reaches the driver."""
    callers = [path.name for path in JS_DIR.glob("*.js") if "chatOpenActTarget.screen" in path.read_text(encoding="utf-8")]
    assert sorted(callers) == ["chat.js", "screen-driver.js"]


def test_a_walk_can_be_undone():
    """Source text: the walk puts a step on the undo stack that returns to where it began."""
    text = (JS_DIR / "screen-driver.js").read_text(encoding="utf-8")
    assert "const from = location.hash" in text
    assert "pushUndo(`Walk to ${last.name}`, () => (location.hash = from)" in text


def test_the_lock_stops_a_running_step_and_escape_is_not_swallowed():
    """L-chat-1012. Measured: after a lock the bar stayed up (old), and one Escape left the settings modal open (old);
    now the walk ends within 231 ms of the lock and one Escape takes down the walk's modal as well."""
    # The walk watches the lock overlay's class itself; app.js carries no event for it (boot script size).
    assert 'lockWatch.observe($("lock-overlay")' in CODE and "lockWatch.disconnect()" in CODE
    assert "app-locked" not in (JS_DIR / "app.js").read_text(encoding="utf-8")
    #: A step in flight is let go of, so the walk does not wait behind the lock for its opener.
    assert "mine.cut = () => resolve(false)" in CODE and "run.cut?.();" in CODE
    assert "if (locked()) return false;" in CODE
    theirs = CODE[CODE.index("function theirs") : CODE.index("const WATCHED")]
    assert "preventDefault" not in theirs and "stopPropagation" not in theirs
