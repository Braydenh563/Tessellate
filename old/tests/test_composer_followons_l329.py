"""Follow-ons keep one subject and act on the last answer (L-chat-329, the composer audit of
2026-12-06, finding 13: about 30 of 53 follow-on turns were wrong).

The frame holds the subject while the verbs change ("when did I last see her" stays about
Priya); "it" right after an answer is that answer's note ("when did I write it", "is it soon");
"the first one", "which one is done" and "shorter" act on the checklist shown; "which is due
first" picks from the dated list shown; a question that points back is never sent to the
general-knowledge refusal.

No model, the 1110 audit notebook, clock fixed at Tuesday 10 November 2026, 09:00.
"""

from __future__ import annotations

import pytest

from tessellate.ai import personal
from tessellate.core import clock
import tests._seed_composer_1110 as seed
from tests._clock import pin_clock
from tests.test_composer_frame_1110 import _talk

NOW = seed.NOW


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


def test_the_frame_keeps_its_subject_while_the_verbs_change(client, session):
    seed.seed(session)
    said = _talk(client, ["who is Priya", "when did I last see her"])
    assert said[1]["frame"]["subject"] == "Priya", said[1]["frame"]
    said = _talk(client, ["tell me about the stats exam", "where is it", "what should I bring to it"])
    assert [s["frame"]["subject"] for s in said] == ["stats exam"] * 3, [s["frame"] for s in said]
    assert "calculator" in said[2]["text"]


def test_it_after_an_answer_is_that_answers_note(client, session):
    seed.seed(session)
    said = _talk(client, ["what is the Harbor launch plan", "when did I write it", "how long is it"])
    assert said[1]["text"] == "You wrote it on 3 September: “Harbor launch plan”.", said[1]["text"]
    #: The note-record answer keeps the frame, so the next "it" is the same note.
    assert said[2]["text"].endswith("to read: “Harbor launch plan”."), said[2]["text"]
    said = _talk(client, ["tell me about the stats exam", "where is it", "what should I bring to it", "is it soon"])
    assert said[3]["text"] == "Yes, soon: 24 November is in 14 days.", said[3]["text"]


def test_item_follow_ons_act_on_the_checklist_shown(client, session):
    seed.seed(session)
    said = _talk(client, ["what's in my shopping list", "shorter", "the first one", "which one is done"])
    assert "- [ ] Milk" in said[0]["text"]
    assert said[1]["text"].endswith(": Milk, Eggs, Bread, Bananas."), said[1]["text"]
    assert said[2]["text"] == "The first item is Milk (not done).", said[2]["text"]
    assert said[3]["text"] == "One of four is ticked off on Shopping: Bread.", said[3]["text"]


def test_which_is_due_first_picks_from_the_dated_list_shown(client, session):
    seed.seed(session)
    said = _talk(client, ["what's coming up", "which is due first"])
    assert "**Thursday 12 November**" in said[0]["text"]
    assert said[1]["text"] == "First up: Plumber is coming Thursday between 8 and 10 (Thursday 12 November).", said[1]["text"]


@pytest.mark.parametrize("asked", ["which is due first", "when did I last feed him", "what's left", "who wrote it", "where is that"])
def test_a_question_that_points_back_is_never_general_knowledge(asked):
    assert not personal.general(asked)


def test_a_world_question_still_is():
    assert personal.general("what's the capital of France")


def _pets(session):
    """A dog defined by name, and the feeding notes that only say "the dog"."""
    from datetime import datetime

    from tessellate.entry import manager

    for made, content in [("2026-06-01T10:00", "# Biscuit\n\nBiscuit is my dog, a three year old beagle. He eats twice a day."),
                          ("2026-11-08T18:00", "Fed the dog at 6pm and walked him round the park."),
                          ("2026-11-09T07:30", "Morning: fed the dog, took the bins out.")]:
        entry = manager.create_entry(session, content, category_name="Life", tags=[])
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()


def test_a_pet_asked_by_pronoun_is_found_by_what_the_notes_call_it(client, session):
    seed.seed(session)
    _pets(session)
    said = _talk(client, ["who is Biscuit", "when did I last feed him"])
    assert "fed the dog, took the bins out" in said[1]["text"], said[1]["text"]
    assert "lemon tree" not in said[1]["text"]


def test_a_sign_off_word_after_an_article_is_the_thing_asked():
    from tessellate.ai import composer_ask

    assert composer_ask.rephrase("when did I last feed the dog").endswith("the dog")
    assert composer_ask.rephrase("where are my keys dog") == "where are my keys"


def test_next_after_that_moves_along_the_dated_list(client, session):
    seed.seed(session)
    said = _talk(client, ["what's coming up", "which is due first", "what's next after that", "and after that"])
    assert said[2]["text"] == "Next: Decision due by 20 November (Friday 20 November).", said[2]["text"]
    assert said[3]["text"].startswith("Next: Check-up booked for 21 November"), said[3]["text"]


def test_open_it_after_a_follow_on_opens_the_note_that_answered(client, session):
    seed.seed(session)
    said = _talk(client, ["tell me about Harbor", "when is the pricing decision due", "open it"])
    assert said[2]["text"].startswith("Here it is: [Harbor pricing notes]"), said[2]["text"]
