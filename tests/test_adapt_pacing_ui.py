"""Source text: which script offers the pace menu and which request says it is unprompted is wiring
between browser files; the routes' behaviour is asserted in test_adapt_feeds.py (L-general-2321)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _js(name):
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_every_suggestion_card_wears_the_one_pace_menu():
    """Source text: a menu built inside a card painter is only reachable in a browser."""
    assert "const adaptPace = {" in _js("dashboard-focus.js")
    for name, call in (
        ("dashboard-focus.js", 'adaptPace.menu("resurface"'),
        ("dash-night.js", 'adaptPace.menu("resurface"'),
        ("status-late.js", 'adaptPace.menu("insight"'),
        ("dash-day.js", 'adaptPace.rows("insight")'),
        ("tag-suggest.js", 'adaptPace.rows("tag")'),
        #: The inbox's choices are rows of each suggestion's one menu (L-ui-modernisation-6974).
        ("suggestions-inbox.js", "adaptPace.rows(kind)"),
    ):
        assert call in _js(name), name
    assert '"link",\n      `${name(s.source_preview)}' in _js("suggestions-inbox.js"), "a suggested link paces as a link"


def test_the_unprompted_surfaces_say_they_are_unprompted():
    """Source text: the URL a widget fetches on its own is a string in a browser file."""
    for name, url in (
        ("dashboard-focus.js", "/resurface?limit=3&unprompted=1"),
        ("dash-night.js", "/resurface/connection?unprompted=1"),
        ("dashboard.js", "/insights/patterns?unprompted=1"),
        ("companion-remark.js", "/insights/remarks?unprompted=1"),
        ("dashboard-activity.js", "/entries/tensions/known?limit=3&unprompted=1"),
        ("dashboard-focus.js", "/adapt/quiet"),
        ("notes-lazy.js", "adaptPace.quiet()"),
        ("tidy.js", "body.quiet ? 0 :"),  # the Notes tab's "Sort them" offer
    ):
        assert url in _js(name), name


def test_the_pace_menu_undoes_by_the_press_it_made():
    """Source text: the Undo is wired in a browser file. The opposite press as Undo left both presses counted."""
    helper = _js("dashboard-focus.js").split("const adaptPace = {")[1].split("Object.assign(window")[0]
    assert "/adapt/undo/${token}" in helper
    assert "inboxPaceMenu" not in _js("suggestions-inbox.js")  # one helper, not a second copy
