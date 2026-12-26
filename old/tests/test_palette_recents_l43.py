"""Source text: the Recent group is built in app-palette.js and no runtime runs it in pytest, so the test holds the functions and the ledger call.

L-ui-modernisation-285: with nothing typed, the palette offers the last few
commands run first, as a "Recent" group (app-palette.js `paletteRecent*`)."""

from __future__ import annotations

from pathlib import Path

from tests import _js_scope

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
PALETTE = _js_scope.unwrapped((JS / "app-palette.js").read_text(encoding="utf-8"))


def _function(name: str) -> str:
    start = PALETTE.index(f"function {name}(")
    end = PALETTE.find("\n  function ", start + 1)
    return PALETTE[start : end if end > 0 else len(PALETTE)]


def test_a_run_command_is_remembered_by_name_in_the_prefs_module():
    assert "paletteRecentPush(name)" in _function("paletteRun")
    push = _function("paletteRecentPush")
    assert 'prefs.json("palette-recent"' in push and 'prefs.setJSON("palette-recent"' in push
    assert "PALETTE_RECENT_MAX" in push


def test_the_empty_list_puts_recents_first_in_their_own_group():
    body = _function("paletteMatches").split("if (!lowered) {")[1].split("//: Typed text")[0]
    assert "paletteRecentRows(base)" in body
    rows = _function("paletteRecentRows")
    assert 'group: "Recent"' in rows


def test_clearing_counts_clears_recents_too():
    text = (JS / "usage-ledger.js").read_text(encoding="utf-8")
    assert 'prefs.remove("palette-recent")' in text
