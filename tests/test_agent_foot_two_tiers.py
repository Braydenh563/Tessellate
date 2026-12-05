"""Source text: the foot's layout is a CSS contract, and no browser runs in the unit suite (the measured widths are in the CHANGELOG line).

The owner, 2026-12-01: the floating agent's foot was "unclean and squashed".
The status wrapped to three lines at 360 wide, Stop fell to its own row, and a
tool label ended in a stray " …". Now: toggle on its own tier, status wrapping
(two lines at most, never cut: INBOX 1778 a stands) beside the menu and Stop.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
JS = (ROOT / "frontend" / "js" / "palette.js").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    start = CSS.rindex(selector + " {")
    return CSS[start : CSS.index("}", start)]


def test_the_toggle_takes_its_own_tier() -> None:
    assert "flex: 1 0 100%;" in _rule(".command-palette-foot > #command-palette-use-note-label")


def test_the_status_wraps_and_is_never_cut() -> None:
    rule = _rule(".command-palette-foot > #command-palette-status")
    assert "flex: 1 1 0;" in rule
    assert "text-overflow" not in CSS[CSS.rindex("Two tiers") :][:3000] and "white-space: nowrap;" not in rule


def test_the_ask_in_the_status_is_held_to_36_characters() -> None:
    assert "text.length > 36 ? `${text.slice(0, 35)" in JS


def test_a_tool_label_has_no_trailing_ellipsis() -> None:
    assert "`${event.label} …`" not in JS


def test_stop_is_the_menus_height() -> None:
    assert "height: var(--control-h-dense);" in _rule(".command-palette-foot > #command-palette-stop")
