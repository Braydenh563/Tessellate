"""Source text: slow inputs in the owner's lag log of 2026-12-12b (L-general-440, Windows).

A forced layout is a read placed after a write, which no test without a browser can time; the
shape that fixed each is pinned here. The timing comes from a probe with Event Timing, the
long-animation-frame API and a trace, at 4x CPU with 300 notes; its numbers are on each test.
"""

from __future__ import annotations

from pathlib import Path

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
