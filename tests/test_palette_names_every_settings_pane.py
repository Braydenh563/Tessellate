"""Every Settings pane has a palette row of its own (L-general-77).

reach.js (2026-11-30) found Settings panes, "Search and index", "What it
learned" and "Web search" among them, that Ctrl+K could not reach: the pane
list (`SETTINGS_SECTIONS`) and the palette's rows (`paletteCommands`) were two
hand-kept lists. A pane added to the first with no row in the second is a
place the keyboard cannot go.
"""

from __future__ import annotations

from tests.test_catalogue_reveal import _list_literal, _palette_rows


def test_every_settings_pane_has_a_palette_row() -> None:
    panes = _list_literal("settings.js", "SETTINGS_SECTIONS")
    named = {key for _name, obj in _palette_rows() for key in _reveals(obj)}
    #: "Keyboard shortcuts" reveals the shortcuts sheet (`reveal: "shortcuts"`), which is that pane's own control.
    missing = sorted(p for p in panes if f"settings:{p}" not in named and p not in named)
    assert not missing, f"Settings panes with no palette row: {missing}"


def _reveals(obj: str) -> list[str]:
    import re

    return re.findall(r'\breveal:\s*"((?:settings:)?[a-z]+)"', obj)
