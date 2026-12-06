"""Source text: the menu row and `openDrafts` are frontend script, and no browser runs in pytest, so the test reads the script's words.

Row 22 (INBOX 1748): a note saved as a draft to clear the box is one press from where it waits.

The dashboard menu gets a Drafts row (count, newest-first title) beside Continue, which skips drafts on purpose; the
row opens the Notes list on the Drafts filter through `openDrafts`, the same state as the sidebar's own Drafts row."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

_JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _body(name: str) -> str:
    # notes-list.js with the pieces split out of it (notes-list-view.js holds `openDrafts`).
    source = frontend_text("dashboard.js") + frontend_text("notes-list.js")
    found = re.search(rf"function {name}\(.*?\) \{{(.*?)\n\}}", source, re.S)
    assert found, f"{name} is gone"
    return found.group(1)


def test_the_dashboard_menu_offers_the_drafts_beside_continue():
    body = _body("dashMoreItems")
    assert "entry.is_draft" in body and "openDrafts()" in body
    assert 'group: "resume"' in body and "waiting" in body


def test_the_row_opens_the_same_state_as_the_sidebar_filter():
    body = _body("openDrafts")
    for needle in ("draftsOnly = true", "favouritesOnly = false", "activeCategory = null", 'showNotesSection("browse")', "renderEntries()"):
        assert needle in body, needle


def test_continue_still_skips_drafts():
    # A draft is not "where you left off": it has no card in the list to flash.
    # One pass now, not a filter (L-world-class-354): a draft is skipped by `continue`.
    assert "entry.is_draft) continue;" in _body("dashContinueNote")
