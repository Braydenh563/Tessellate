"""Findings of the 2026-12-22 audits that no row held: the bin's words, the phone's New note button, a file that throws."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_menu_item_that_bins_says_move_to_bin():
    """Source text: the words are the finding (DESIGN.md, the bin)."""
    for name in ("contacts.js", "tasks-acts.js", "meetings-recordings-more.js", "library-links.js", "library-render.js"):
        src = frontend_text(name)
        assert "ph:trash Move to bin" in src, name
    assert "confirmDialog(`Delete “${item.title}”" not in frontend_text("library-render.js"), "Undo brings a file back, so no question"


def test_a_file_that_loads_then_throws_is_said():
    """Source text: a browser shows it; the listener is taken off again once the file has run."""
    src = frontend_text("app.js")
    assert 'if (threw) toast("Part of the app did not load."' in src
    assert 'window.removeEventListener("error", seen)' in src
