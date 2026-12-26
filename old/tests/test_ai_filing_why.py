"""A filing the model made shows a reason (L-general-603): `why ''` on 22 of 22 notes filed by the model."""

from __future__ import annotations

from tessellate.entry import manager, service
from tests._app_js import frontend_text


def _filed_by_ai(session, text, category):
    entry = manager.create_entry(session, text, category_name=category, ai_confidence=82)
    entry.filing_state = manager.AUTO_FILED
    entry.user_filed = False
    session.commit()
    return entry


def test_a_model_filing_the_notebook_agrees_with_says_the_shared_words(session):
    for text in ("Golf swing drills", "Nine holes of golf on Sunday", "Golf clubs need new grips"):
        manager.create_entry(session, text, category_name="Hobbies")
    session.commit()
    entry = _filed_by_ai(session, "Golf lesson booked with the club pro", "Hobbies")
    status = service.filing_status(session, entry)
    assert status["filed_by"] == "ai"
    assert status["why"].startswith("Your notes agree: ") and "golf" in status["why"].lower(), status["why"]
    assert status["why"][len("Your notes agree: ")].islower()


def test_a_model_filing_nothing_in_the_notebook_backs_says_so(session):
    manager.create_entry(session, "Golf swing drills", category_name="Hobbies")
    session.commit()
    entry = _filed_by_ai(session, "zxqv plorb wend", "Hobbies")
    assert service.filing_status(session, entry)["why"] == service.AI_ALONE_WHY


def test_a_note_the_person_filed_carries_no_model_reason(session):
    entry = manager.create_entry(session, "Golf swing drills", category_name="Hobbies")
    entry.user_filed = True
    session.commit()
    assert service.filing_status(session, entry)["why"] == ""


def test_the_saved_line_shows_the_reason():
    """Source text: the saved status appends the reason to a model filing's line."""
    text = frontend_text("capture-save.js")
    assert 'status.filed_by === "ai" && status.why' in text
    #: Without the number since L-general-3201.
    assert "“${status.category}”.${why}`" in text
