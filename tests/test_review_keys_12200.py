"""Source text: the sheet needs the app's global scope; a browser sweep drove it (2026-12-27: Space then 3 graded one card,
8 due to 7, and the note's name opened the note).

The review sheet is used from the keyboard, and each card leads back to its note (L-general-12200). Measured before: no
keys, and "From Cell biology" was plain text.
"""

from pathlib import Path

SRS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "srs.js").read_text(encoding="utf-8")


def test_space_reveals_and_the_digits_grade() -> None:
    assert 'event.key === " "' in SRS and "/^[1-4]$/.test(event.key)" in SRS
    assert "answer.focus();" in SRS, "focus must not land on Again, or the Space that revealed would grade"


def test_a_card_opens_the_note_it_came_from() -> None:
    assert "flashEntry(id)" in SRS


def test_adding_cards_offers_the_review_at_once() -> None:
    menu = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-menu.js").read_text(encoding="utf-8")
    assert 'added to your review.`, "Review"' in menu
