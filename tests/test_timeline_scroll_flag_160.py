"""Source text: the cost is a style invalidation in a browser trace, which no unit test can run (L-general-160).

The scroll flag must not restyle the Timeline's 2,000 row shells.

`data-scrolling` on <html> met a rule that names the `li` tag, so every `li` in
the page (the Timeline's row shells included) was restyled twice per gesture:
traced at 4x CPU over 15 wheel ticks, 1,575 ms of style recalc, 926 ms with the
flag off. The Timeline's scroll no longer sets it.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL_JS = (ROOT / "frontend/js/shell-reminders.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_timeline_scroll_sets_no_flag():
    start = SHELL_JS.index('"scroll",', SHELL_JS.index("let pageScrollingTimer"))
    body = SHELL_JS[start : start + 1500]
    assert body.index('event.target.id === "timeline-scroll"') < body.index("setAttribute")


def test_no_root_flag_rule_names_a_timeline_row():
    root_rules = re.findall(r":root\[data-scrolling\][^{]*\{", CSS)
    assert root_rules
    assert not [r for r in root_rules if "timeline-row" in r]


def test_the_empty_state_rule_is_a_class_not_a_has():
    # `.card:has(> #timeline-empty:not(.hidden))` re-matched on every row fill (a row replaced inside the card):
    # style recalc over 15 ticks at 4x CPU 973 ms with it, 740 as a sibling :has, 670 as a class.
    css = (ROOT / "frontend/css/06-timeline-dialogs.css").read_text(encoding="utf-8")
    assert "#timeline-empty:not(.hidden)" not in css
    assert ".timeline-body.is-empty {" in css
    js = (ROOT / "frontend/js/timeline.js").read_text(encoding="utf-8")
    # Moved (layout pass, 2026-12-22): a search with no match draws no row either, and left the strip alone at the card's edge.
    assert "timelineBodyEmpty(!calendar && rows.length === 0)" in js
    assert js.count("timelineBodyEmpty(") >= 4


def test_ui_settle_shows_its_rows_together_and_never_by_nth_child():
    # `.ui-settle > :nth-child(n)` flagged the list as positional for good: every row replaced in it later
    # restyled all the rows after it (Timeline, 15 ticks at 4x CPU: recalc 821 ms, 324 ms without the rules).
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ":is(.entry-list, .open-list) li.swipe-right::before" in css
    # Nor inside another rule's `:not()`: library-lazy.css kept 42 of them after the rules had gone (L-general-780).
    for path in sorted((ROOT / "frontend/css").glob("*.css")):
        assert ".ui-settle > :nth-child" not in path.read_text(encoding="utf-8"), path.name
        # Nor the class at all: taken off after the fade, it restyled every row of the list (455 at 500 notes, L-general-2783).
        assert ".ui-settle" not in path.read_text(encoding="utf-8"), path.name
    # And no stagger from the script either: a list arrives as one piece (the owner, 2026-12-22).
    js = (ROOT / "frontend/js/notes-list-load.js").read_text(encoding="utf-8")
    assert "transition-delay" not in js and "transitionDelay" not in js
    clear = js[js.index("function clearSkeletons(") :]
    clear = clear[: clear.index("\n}\n")]
    assert 'classList.add(' not in clear and 'row.animate([{ opacity: 0 }, {}], uiTiming("base"))' in clear
