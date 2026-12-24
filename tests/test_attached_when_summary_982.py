"""L-chat-982: with a note attached, "when is it" is that note's date after another answer, and
"summarise this" with a history summarises the open or attached note (measured against the first turn)."""
from __future__ import annotations

import pytest

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

BOILER = (
    "# Boiler\n\nBoiler service is booked for 14 January at 10am with Gas Safe.\n\nThe engineer is called Dev and wants the loft hatch cleared.\n\n"
    "Last year the service cost 90 pounds and the flue was checked.\n\n- Clear the loft hatch\n- Leave the key with Mo"
)


@pytest.fixture
def seeded(client, session):
    manager.create_entry(session, "# Plumber\n\nThe plumber comes on Tuesday 22 December at 9am to fix the tap.")
    boiler = manager.create_entry(session, BOILER)
    session.commit()
    first = _ask(client, "what do I know about the plumber?", use_tools=False)["text"]
    assert "22 December" in first, first
    return boiler.id, [{"question": "what do I know about the plumber?", "answer": first}]


WHEN = ["when is it", "when is it?", "when is this", "when is that", "when is it due", "when is that happening", "when is it happening", "when does it happen"]


@pytest.mark.parametrize("question", WHEN)
def test_when_is_it_after_another_answer_leads_with_the_attached_notes_date(client, seeded, question):
    boiler, history = seeded
    text = _ask(client, question, use_tools=False, note_ids=[boiler], history=history)["text"]
    assert "14 January" in text and "22 December" not in text and "plumber" not in text.lower(), text
    assert text.index("14 January") < 80, text


@pytest.mark.parametrize("question", WHEN[:3])
def test_when_is_it_with_one_note_attached_and_no_history_is_that_notes_date(client, seeded, question):
    boiler, _ = seeded
    assert "14 January" in _ask(client, question, use_tools=False, note_ids=[boiler])["text"]


def test_the_same_question_unattached_still_follows_the_answer_before(client, seeded):
    _, history = seeded
    assert "22 December" in _ask(client, "when is it", use_tools=False, history=history)["text"]


SUMMARISE = ["summarise this", "summarise it", "give me a summary of this", "what is this about"]


@pytest.mark.parametrize("key", ["open_note_id", "note_ids"])
@pytest.mark.parametrize("question", SUMMARISE)
def test_summarise_this_after_an_answer_is_the_first_turns_summary_of_the_note(client, seeded, question, key):
    boiler, history = seeded
    given = boiler if key == "open_note_id" else [boiler]
    first = _ask(client, question, use_tools=False, **{key: given})["text"]
    after = _ask(client, question, use_tools=False, history=history, **{key: given})["text"]
    assert "five points" in after and "Boiler" in after and "22 December" not in after, after
    assert after == first, (first, after)
