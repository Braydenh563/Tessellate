"""What stands in a note joined to the thing asked about only by its people is found, and said to be read that way
(L-chat-9651); and a line that names its own day is not told as the doing of the day it was written (L-chat-9650)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from tessellate.ai import cite_marks, composer_digest
from tessellate.core import deps
from tessellate.core.database import Entry
from tests._clock import pin_clock
from tests.test_note_named_8504 import answer_text

HARLOW = (4, "Harlow\nPriya, Sam and Lena are on it. The clinic pays monthly.")
MET = (2, "Met Priya and Sam. Launch is 26 January, slides by the 20th.")


NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)


@pytest.fixture()
def ask(client, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def say(question: str, *notes: tuple[int, str]) -> str:
        ids = [client.post("/entries", json={"content": text}).json()["id"] for _ago, text in notes]
        with deps.get_db().session() as session:
            for made, (ago, _text) in zip(ids, notes, strict=True):
                session.get(Entry, made).created_at = NOW - timedelta(days=ago)
            session.commit()
        return answer_text(client.post("/chat/stream", json={"question": question}))

    return say


@pytest.mark.parametrize("question", ["When does Harlow launch?", "when is the Harlow launch", "what date is the harlow launch?", "is there a launch date for Harlow?"])
def test_a_day_joined_only_by_the_people_is_found_and_says_so(ask, question):
    said = ask(question, HARLOW, MET, (6, "Bought tomatoes and basil"))
    assert "26 January" in said and "does not name it" in said, said
    assert "Priya and Sam" in said and "[Harlow](#/notes/" in said, said
    #: The date is never led with, nor bold: the thing's own note first, the other as another.
    assert said.index("[Harlow](#/notes/") < said.index("26 January") and "**" not in said, said
    assert "gives no date" in said and "Another note" in said, said


def test_a_price_is_joined_the_same_way(ask):
    said = ask("how much is the Harlow deposit?", HARLOW, (2, "Coffee with Lena and Sam, the deposit is £400."))
    assert "£400" in said and "does not name it" in said, said


@pytest.mark.parametrize("notes", [
    (HARLOW, (2, "Met Priya about the garden. Launch is 26 January.")),
    (HARLOW, (2, "Met Priya and Sam. The launch of Orchid is 26 January.")),
    (HARLOW, MET, (5, "Orchid\nPriya and Sam again, launch some time in spring.")),
], ids=["one person is no join", "another thing's launch", "the same people launch two things"])
def test_people_alone_do_not_join_what_may_be_something_else(ask, notes):
    said = ask("When does Harlow launch?", *notes)
    assert "does not name it" not in said, said


@pytest.mark.parametrize("other", [
    "Met Priya and Sam about the newsletter. Launch is 3 March.",
    "met Priya and Sam regarding newsletter. Launch is 3 March.",
    "Met Priya and Sam for the newsletter. Launch is 3 March.",
    "Met Priya and Sam. The newsletter launch is 3 March.",
    "Met Priya and Sam. Launch of the newsletter is 3 March.",
    "Met Priya and Sam. newsletter: launch is 3 March.",
])
def test_a_note_that_names_another_topic_is_not_joined_whatever_its_case(ask, other):
    said = ask("When does Harlow launch?", HARLOW, (9, "Met Priya and Sam. Launch is 26 January."), (2, other))
    assert "26 January" in said and "3 March" not in said, said


def test_another_headed_note_of_theirs_is_never_joined(ask):
    said = ask("When does Harlow launch?", HARLOW, (9, "Met Priya and Sam. Launch is 26 January."), (2, "Newsletter catch-up\nPriya and Sam came. Launch is 3 March."))
    assert "does not name it" not in said, said


def test_where_the_joined_days_disagree_none_leads_in_bold(ask):
    said = ask("When does Harlow launch?", HARLOW, (9, "Met Priya and Sam. Launch is 26 January."), (2, "Saw Priya and Sam. Launch is 3 March."))
    assert "26 January" in said and "3 March" in said and "**" not in said, said


def test_the_note_that_names_it_is_the_one_that_answers(ask):
    said = ask("When does Harlow launch?", HARLOW, MET, (3, "Harlow launch is 2 February, all agreed."))
    assert "2 February" in said and "does not name it" not in said, said


@pytest.mark.parametrize("ago", [0, 1, 12])
@pytest.mark.parametrize("note", ["Lisbon trip: I now fly out Saturday 9 January", "Lisbon trip\nI now fly out Saturday 9 January"])
def test_a_line_that_names_its_own_day_is_not_the_doing_of_the_day_it_was_written(ago, note):
    today = date(2026, 12, 27)
    notes = [
        {"id": 1, "content": note, "created_at": f"{today - timedelta(days=ago)}T10:00:00"},
        {"id": 2, "content": "Lisbon trip\nFlights booked for 8 January, staying near the river.", "created_at": "2026-12-08T10:00:00"},
    ]
    said = cite_marks.plain(composer_digest.answer("What's the latest on Lisbon?", notes, today=today)["text"])
    assert said.startswith("You now fly out Saturday 9 January"), said


def test_a_thing_done_that_day_still_says_the_day():
    today = date(2026, 12, 27)
    notes = [{"id": 1, "content": "Lisbon trip: we moved the dinner to 12 January", "created_at": "2026-12-26T10:00:00"}]
    said = composer_digest.answer("What's the latest on Lisbon?", notes, today=today)["text"]
    assert said.startswith("Yesterday, you moved the dinner to 12 January"), said


@pytest.mark.parametrize("question", ["how old am I?", "where do I live?", "what is my name?"])
def test_a_question_about_the_person_is_not_asked_of_the_last_answers_note(question):
    """In a running chat "how old am I?" was read as "how old am I about the library membership" and quoted "router is old"."""
    from tessellate.ai import composer_dialogue

    frame = {"note_ids": [8], "subject": "renew the library membership", "person": "", "ask": "did I renew the library membership?", "dates": [], "window": [], "items": []}
    history = [{"question": frame["ask"], "answer": "Yes.", "frame": frame, "used": "notes"}]
    assert composer_dialogue.follow_on(question, history) is None
