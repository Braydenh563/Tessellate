"""Source text: where a phone's notice stands is decided in toast-place.js from live boxes, so this reads the two rules.

Tester 2026-12-27, 390x844 (L-ui-modernisation-12050): a theme toast covered both rows of Forks of this chat, and the
reminders toast covered the search's first result and Sort. Measured after: above the sheet (169 to 279, sheet from 287);
at the search's foot (726 to 836).
"""

from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "toast-place.js").read_text()


def _body(name: str) -> str:
    start = JS.index(f"function {name}(box)")
    return JS[start:JS.index("\n  }\n", start)]


def test_an_undo_stands_above_a_sheet_that_leaves_room():
    body = _body("overSheet")
    assert "sheet.getBoundingClientRect().top - GAP - height" in body
    assert body.index("clear >= GAP") < body.index("const foot = innerHeight - GAP")


def test_the_phone_search_takes_its_notice_at_the_foot():
    body = _body("overFinder")
    assert "#finder-overlay:not(.hidden)" in body and 'box.style.bottom = `${GAP}px`' in body
    assert "overFinder(box) || overSheet(box)" in JS
