"""The Library's kind chips are drawn, not hidden by an `undefined` force.

`classList.toggle(name, undefined)` is a plain toggle, so `is-empty` (display
none) landed on every chip whose kind had items and was not a sub-tab: the
whole row, Bin included, was 0 px wide on a notebook with content, and the
3-click sweep could not reach the bin (L-world-class-402). The force must be
a boolean.
"""

from __future__ import annotations

import re

from tests._app_js import FRONTEND_DIR


def test_the_empty_chip_force_is_a_boolean():
    """Source text: classList.toggle's force argument misbehaves only in a DOM; this pins that a boolean is passed."""
    # The chip row moved to library-doc-types.js in the PR 227 merge.
    js = "".join((FRONTEND_DIR / "js" / f).read_text(encoding="utf-8") for f in ("library.js", "library-doc-types.js"))
    match = re.search(r'classList\.toggle\(\s*"is-empty",\s*(.+?),?\s*\);', js, re.S)
    assert match, "the library chip's is-empty toggle moved"
    assert match.group(1).strip().startswith("Boolean("), match.group(1)


def test_the_remind_me_tile_focuses_after_the_tab_has_arrived():
    """`switchTab` is async: a same-turn `focus()` hit a page not yet drawn and
    left the caret on the body (clicks.js, L-world-class-402)."""
    js = (FRONTEND_DIR / "js" / "dashboard.js").read_text(encoding="utf-8")
    tile = js[js.index('id: "remind-me"') :][:400]
    assert re.search(r'run:\s*async[^{]*\{\s*await switchTab\("reminders"\);\s*\$\("reminder-magic"\)\.focus\(\)', tile), tile
