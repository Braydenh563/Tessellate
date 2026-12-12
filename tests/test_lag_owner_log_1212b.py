"""Source text: slow inputs in the owner's lag log of 2026-12-12b (L-general-440, Windows).

A forced layout is a read placed after a write, which no test without a browser can time; the
shape that fixed each is pinned here. The timing comes from a probe with Event Timing, the
long-animation-frame API and a trace, at 4x CPU with 300 notes; its numbers are on each test.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.test_lag_attribution_1031 import _node as _lag_node

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _fn(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    depth = 0
    for i in range(source.index(") {", start) + 2, len(source)):
        depth += source[i] == "{"
        depth -= source[i] == "}"
        if depth == 0:
            return source[start : i + 1]
    raise AssertionError(name)


def test_a_notes_subtab_switch_styles_the_arriving_panel_once() -> None:
    # keydown on the active #notes-subtabs button: `void arriving.offsetWidth` restarted the fade
    # with a forced style and layout of the panel (39 + 20 ms at 4x), adding the class after it
    # styled the same ~300 elements again (22 ms), `getAnimations()` forced a third pass, and
    # `focus()` inside the button loop forced one more per button. The fade now starts because the
    # panel goes from `display: none` to shown with the class on (it is taken off when hidden).
    show = _fn((JS / "navigation-tabs.js").read_text(encoding="utf-8"), "showNotesSection")
    assert "offsetWidth" not in show and "getAnimations" not in show
    loop = show.index('for (const button of document.querySelectorAll("#notes-subtabs button"))')
    loop_end = show.index("}", show.index("button.tabIndex", loop))
    assert ".focus(" not in show[loop:loop_end]
    assert show.index(".focus(", loop_end) > loop_end
    assert 'card.classList.remove("section-arriving")' in show


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_hover_that_ran_no_work_of_its_own_is_not_a_slow_input() -> None:
    # pointerout on #whiteboard-container: 352 ms, 343 of them after its handlers. At 4x CPU the
    # same move ran 0 ms of handlers in 16 to 48 ms; its delay is the frame it queued behind,
    # which has its own row. A hover that ran work (the 255 ms strip `pointerover`) still logs.
    out = _lag_node(
        r"""
let t = 9_000_000; Date.now = () => (t += 1000);
const board = el("DIV", "whiteboard-container", root);
run("lagInput")({ name: "pointerout", duration: 352, target: board, startTime: 0, processingStart: 0, processingEnd: 9 });
run("lagInput")({ name: "pointerover", duration: 300, target: board, startTime: 0, processingStart: 5, processingEnd: 260 });
run("lagInput")({ name: "pointerup", duration: 456, target: board, startTime: 0, processingStart: 0, processingEnd: 4 });
console.log(JSON.stringify(run("LAG.queue").map((e) => e.cause)));
"""
    )
    assert out == ["pointerover on div#whiteboard-container", "pointerup on div#whiteboard-container"]


def test_glide_strip_animates_before_it_writes_the_glide_properties() -> None:
    # The resize write phase (prefs.js runResizeJobs) ran `strip.animate` after the `--glide-*`
    # writes: animate on a pseudo-element settles style first, a pass over every descendant that
    # inherits the properties (3.4 to 10.3 ms UpdateLayoutTree at 4x, L-world-class-952). Started
    # before the writes it finds style clean; the frame paints both together.
    source = (JS / "shell-reminders.js").read_text(encoding="utf-8")
    start = source.index("const draw = (seen) =>")
    draw = source[start : source.index("const place = (move)", start)]
    assert draw.index("strip.animate(") < draw.index('strip.style.setProperty(`--glide-${k}`')
    assert draw.index("strip.animate(") < draw.index('strip.classList.add("has-glide")')
