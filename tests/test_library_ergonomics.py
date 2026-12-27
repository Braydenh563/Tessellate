"""The Library's keyboard, its remembered sort, and the Timeline's grouping (libtl-0926).

Measured with the probes in `scratchpad/ui-sweeps/libtlaudit.js` on a
thousand-note seed: Tab from the search went 400 presses without leaving
the grid (every card was three stops and the grid grows as it scrolls), and
the All view's sort was the one Library sort not kept across a reload.
"""

import re
from pathlib import Path
from tests._app_js import frontend_text

from tests._js_run import function, run

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = frontend_text("library.js")
NAVIGATION = frontend_text("navigation.js")


def _function(name: str) -> str:
    start = LIBRARY.index(f"function {name}(")
    depth = 0
    for index in range(LIBRARY.index(") {", start) + 2, len(LIBRARY)):
        if LIBRARY[index] == "{":
            depth += 1
        elif LIBRARY[index] == "}":
            depth -= 1
            if depth == 0:
                return LIBRARY[start : index + 1]
    raise AssertionError(name)


def test_a_card_is_built_off_the_tab_order_with_its_controls():
    card = _function("libraryCard")
    assert "card.tabIndex = 0;" not in card
    assert card.rstrip().endswith("setLibraryCardStop(card, false);\n  return card;\n}")
    stop = _function("setLibraryCardStop")
    # The card's stop is its title, the one control that opens it (INBOX 433,
    # tests/test_nested_interactive.py), set with the tick and the menu.
    assert "control.tabIndex = on ? 0 : -1" in stop
    assert "LIBRARY_CARD_STOPS" in stop
    assert 'const LIBRARY_CARD_STOPS = ".card-open, .library-card-tick, .library-card-menu > button";' in LIBRARY


def test_the_grid_always_has_one_stop_and_it_follows_the_focus():
    assert "ensureLibraryGridStop(grid);" in LIBRARY
    ensure = _function("ensureLibraryGridStop")
    assert "grid.dataset.stopKey" in ensure
    # The grid wires its listeners once (the `onSurface` wire after libraryCard, L-general-673), so the focus one is on `grid`, not `$("library-grid")`.
    listener = LIBRARY[LIBRARY.index('grid.addEventListener("focusin"') :][:600]
    assert 'setLibraryCardStop(open.closest(".library-card"), false)' in listener
    assert "setLibraryCardStop(card, true)" in listener
    # The arrow keys that move between the cards are the shared ones.
    assert '["#library-grid", ".library-card .card-open"]' in NAVIGATION


def test_the_all_view_sort_is_remembered_like_the_other_library_sorts():
    assert 'const LIBRARY_SORT_KEY = "library-sort";' in LIBRARY
    assert "prefs.set(LIBRARY_SORT_KEY, event.target.value)" in LIBRARY
    assert "prefs.get(LIBRARY_SORT_KEY, null)" in LIBRARY
    # Only a value the select offers is restored.
    assert "[...select.options].some((o) => o.value === stored)" in LIBRARY


def test_the_archive_and_drafts_empty_states_are_sentences_without_a_false_offer():
    # Measured on every chip at zero: "No archived yet." with a Create beside
    # it, offering to make something that would not appear there.
    #: Highlights (BACKLOG 109.4) is a collection of what you marked, no Create either.
    assert re.search(r'"archived", "shelved"(, "\w+")*\]\.includes\(libraryKind\)', LIBRARY)
    says = LIBRARY[LIBRARY.index("const LIBRARY_EMPTY_SAYS = {") :][:400]
    assert 'shelved: "Nothing archived yet."' in says
    assert "LIBRARY_EMPTY_SAYS[libraryKind]" in LIBRARY


def test_the_timeline_grouping_is_remembered_and_its_band_filter_is_not():
    timeline = frontend_text("timeline.js")
    assert 'const TIMELINE_GROUP_KEY = "timeline-group";' in timeline
    assert "prefs.set(TIMELINE_GROUP_KEY, event.target.value)" in timeline
    assert "prefs.get(TIMELINE_GROUP_KEY, null)" in timeline
    band = timeline[timeline.index('$("timeline-band").addEventListener("change"') :][:300]
    assert "localStorage" not in band


def test_a_card_with_one_action_is_that_button_not_a_menu_of_one_row():
    """A search's link, recording or contact card offers only Copy title; a ⋯ that opened one row was two presses for
    one act (L-general-6364, two menus of one item). Run: the button is named for the card and does the act."""
    seen = run(
        function("library-cards.js", "libraryCard.single"),
        """
        const libraryCard = {}, ran = [];
        const document = { createElement: () => ({ kids: [], dataset: {}, append(k) { this.kids.push(k); } }) };
        const smallButton = (label, title, run) => ({ label, title, run });
        """,
        """
        const wrap = libraryCard.single({ label: "ph:copy Copy title", run: (on) => ran.push(on) }, "Harbour");
        const button = wrap.kids[0];
        button.run({ currentTarget: "the button" });
        return [wrap.className + ("rowMenu" in wrap.dataset ? " right-clickable" : ""), button.label, button.title, ran];
        """,
    )
    assert seen == ["menu-wrap right-clickable", "ph:copy", "Copy title: Harbour", ["the button"]]
