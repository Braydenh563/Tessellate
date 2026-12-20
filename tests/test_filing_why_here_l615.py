"""Source text: the card is drawn in a browser, so the wiring is read from the scripts; the payload tests run.

L-general-615: the reason a note is filed where it is stays reachable on its card.

The toast said it once; the card kept a `title` on the chip, which touch and keyboard
cannot reach, and a note waiting for a category said nothing. The server recomputes the
reason on demand (`filing_status`) and says on the entry payload whether the note needs a
category; the card's chip menu leads with the reason and a needs-a-category chip offers the
choices."""

from __future__ import annotations

from tessellate.api import entry_out
from tessellate.entry import manager, service
from tests._app_js import app_js_text, frontend_text

GYM = (
    ("Squats and deadlifts at the gym", "Gym"),
    ("Gym session: bench press and rows", "Gym"),
    ("Pasta with garlic and olive oil recipe", "Kitchen"),
    ("Kitchen: bake bread with rye flour", "Kitchen"),
)


def _notes(session) -> None:
    for content, category in GYM:
        manager.create_entry(session, content, category_name=category)
    session.commit()


def test_a_note_filed_by_words_carries_its_reason_after_the_toast(session):
    _notes(session)
    entry = manager.create_entry(session, "Leg day: squats and deadlifts at the gym", category_name="Gym")
    entry.filing_state = manager.WORDS_FILED
    entry.user_filed = False
    entry.ai_confidence = 70
    session.commit()
    status = service.filing_status(session, entry)
    assert status["filed_by"] == "words" and status["why"], status


def test_a_note_filed_by_the_model_carries_its_reason(session):
    _notes(session)
    entry = manager.create_entry(session, "zxqv plorb wend", category_name="Gym", ai_confidence=82)
    entry.filing_state = manager.AUTO_FILED
    entry.user_filed = False
    session.commit()
    status = service.filing_status(session, entry)
    assert status["filed_by"] == "ai" and status["why"] == service.AI_ALONE_WHY


def test_a_note_the_person_filed_has_no_stored_reason(session):
    _notes(session)
    entry = manager.create_entry(session, "Leg day at the gym", category_name="Gym")
    entry.user_filed = True
    session.commit()
    status = service.filing_status(session, entry)
    assert status["filed_by"] == "user" and status["why"] == ""


def test_a_held_note_needs_a_category_and_a_deliberate_one_does_not(session):
    held = manager.create_entry(session, "Something unclear", category_name=manager.UNCATEGORISED)
    held.user_filed = False
    held.ai_confidence = 0
    mine = manager.create_entry(session, "Left alone on purpose", category_name=manager.UNCATEGORISED)
    mine.user_filed = True
    filed = manager.create_entry(session, "Squats", category_name="Gym")
    filed.user_filed = True
    session.commit()
    assert entry_out.to_out(session, held).needs_category is True
    assert entry_out.to_out(session, mine).needs_category is False
    assert entry_out.to_out(session, filed).needs_category is False


def test_a_note_still_filing_does_not_need_a_category_yet(session):
    entry = manager.create_entry(session, "Saving", category_name=manager.UNCATEGORISED)
    entry.user_filed = False
    entry.filing_state = "pending"
    session.commit()
    assert entry_out.to_out(session, entry).needs_category is False


def test_the_chip_menu_leads_with_the_reason_and_a_move():
    text = frontend_text("chip-menus.js")
    assert "/filing`" in text and "Not right? Move" in text
    body = text[text.index("function openCategoryChipMenu"):]
    assert body.index("Not right? Move") < body.index("Show notes in"), "the why row is first"
    assert "chooseNoteCategory([entry.id]" in body


def test_the_card_shows_a_needs_a_category_chip_and_drops_the_title_only_reason():
    js = app_js_text()
    assert "Needs a category" in js and "entry.needs_category" in js
    assert "openCategoryChipMenu(wait, entry, true)" in js
    assert "Filed by Atlas, ${entry.ai_confidence}% sure`;" not in js
    assert "Filed from your words, ${entry.ai_confidence}% sure`" not in js
