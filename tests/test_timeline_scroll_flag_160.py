"""Source text: the cost is a style invalidation in a browser trace, which no unit test can run (L-general-160).

A scroll must not restyle every row of the page.

`data-scrolling` on <html> met a rule that names the `li` tag, so every `li` in
the page (the Timeline's 2,000 row shells included) was restyled twice per
gesture: traced at 4x CPU over 15 wheel ticks, 1,575 ms of style recalc, 926 ms
with the flag off. The Timeline's scroll stopped setting it first; now no scroll
does (12 wheel ticks of Notes at 3,000 notes: 6,515 rows restyled, 37 without it).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL_JS = (ROOT / "frontend/js/shell-reminders.js").read_text(encoding="utf-8")


def test_no_scroll_sets_a_flag_and_no_rule_reads_one():
    listener = SHELL_JS[SHELL_JS.index("function onScrollEdge(event) {") :].split("\n}\n")[0]
    assert "scrollEdgeQueue.at = event.timeStamp;" in listener.split("\n")[1]
    assert "setAttribute" not in listener
    for path in sorted((ROOT / "frontend").glob("[cj]s*/*.[cj]s*")):
        assert "data-scrolling" not in path.read_text(encoding="utf-8"), path.name


def test_a_row_passed_by_a_scroll_finishes_its_ease_at_once():
    body = SHELL_JS[SHELL_JS.index('document.addEventListener("transitionrun"') :].split("\n});")[0]
    assert "event.timeStamp - scrollEdgeQueue.at < 150" in body and "ease.finish()" in body
    # Every list the CSS rule named: notes, library, documents, bookmarks, pictures, skills.
    for row in ("#entry-list > li", ".library-card", ".doc-list-item", ".bookmark-row", ".library-image-tile", ".skill-card"):
        assert row in body


def test_no_rule_asks_a_has_before_a_sibling():
    # One `a:has(...) ~ b` anywhere makes a change inside any element that has a `:has()` rule restyle every sibling
    # after it: a note card hovered during a scroll restyled the whole list below it (Notes, 12 wheel ticks at 4x CPU:
    # 1,160 ms of style, 553 with this rule's class and no scroll flag, medians of three runs in turn). Say it with a class.
    # `+` reaches one sibling, and is left alone.
    for path in sorted((ROOT / "frontend/css").glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for rule in re.findall(r"(?:(?<=[{}])|\A)([^{}]*:has\([^{}]*)\{", css):
            assert not re.search(r":has\((?:[^()]|\([^()]*\))*\)\S*\s*~", rule), f"{path.name}: {rule.strip()[:120]}"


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
