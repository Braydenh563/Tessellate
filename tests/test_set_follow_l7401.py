"""An act on what the last answer was about, and on sets named as a person names them (L-chat-7401, the blind test of
2026-12-27): "which notes have no category", then "move them all to home". Clock: Wednesday 23 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._chat_acts import ask, run
from tests.test_table_sets_l7401 import _fixed_now, ids, reached  # noqa: F401  # fixtures


@pytest.fixture()
def logs(session, ids):  # noqa: F811
    for key, name, day in (("read9", "Reading log 9", (2026, 9, 4)), ("read11", "Reading log 11", (2026, 11, 4)), ("run8", "Running log 8", (2026, 8, 4)), ("run11", "Running log 11", (2026, 11, 9)), ("garden11", "Garden log 11", (2026, 11, 12))):
        entry = manager.create_entry(session, f"# {name}\n\nWe wrote down the parts that mattered.")
        manager.update_entry(session, entry, tags=["garden"] if "Garden" in name else ["books"])
        entry.created_at = datetime(*day, 12, 0)
        session.commit()
        ids[key] = entry.id
    return ids


def after(client, first: str, then: str):
    line, act = ask(client, first)
    turn = {"question": first, "answer": line or "Here they are."}
    return ask(client, then, [turn])


@pytest.mark.parametrize(("first", "then", "want", "words"), [
    ("which notes have no category", "move them all to home", {"pack", "wifi", "bees", "blank", "blank2"}, "with no category to Home"),
    ("which notes have no tags", "tag them inbox", {"wifi", "bees", "blank", "blank2"}, "#inbox"),
    ("which notes have only a title", "delete those", {"blank", "blank2"}, "bin"),
    ("which notes are tagged work", "pin those", {"work", "hiring"}, "Favourites"),
    ("which notes are tagged work", "not the hiring one though, just archive the rest", {"work"}, "Budget meeting"),
    #: "Not X, archive those" is the list without X. This once took X alone: X was named to be kept, so the wrong note went.
    ("archive my notes tagged travel", "wait not the packing one, archive those", {"trip"}, "Archive"),
    ("which notes are tagged work", "keep the hiring one and delete the rest", {"work"}, "Hiring plan"),
    ("which notes are tagged work", "delete all but the last", {"work"}, "leaving out the oldest"),
    ("which notes are tagged work", "delete everything except hiring", {"work"}, "leaving out"),
    ("which notes have no category", "not the january ones though, delete those", {"bees", "blank", "blank2"}, "leaving out the notes from January"),
    ("what did i write in january", "ok bin them", {"pack", "wifi"}, "bin"),
])
def test_them_is_what_the_last_answer_listed(client, ids, first, then, want, words):  # noqa: F811
    line, card = after(client, first, then)
    assert card, line
    assert reached(card, ids) == want, card["label"]
    assert words in card["label"] or words in line


def test_those_reminders(client, session, ids):  # noqa: F811
    session.scalars(select(Reminder).where(Reminder.text == "Pay rent")).one().due_at = datetime(2026, 12, 21, 9, 0)
    session.commit()
    line, card = after(client, "which reminders are late", "push those to low priority")
    assert card and "Pay rent" in str(card) and "Dentist" not in str(card), line
    line, card = ask(client, "change the overdue reminder to high priority")
    assert card and "Pay rent" in str(card) and "Dentist" not in str(card), line
    line, card = ask(client, "set dentist and call anna to high priority")
    assert card and "Dentist" in str(card) and "Call Anna" in str(card) and "Pay rent" not in str(card), line


@pytest.mark.parametrize("then", ["what do those say", "tell me more about them", "are those important"])
def test_a_question_about_them_is_no_act(client, ids, then):  # noqa: F811
    _, card = after(client, "which notes have no category", then)
    assert card is None


@pytest.mark.parametrize(("sentence", "want"), [
    ("archive the reading logs", {"read9", "read11"}),
    ("trash all the reading logs", {"read9", "read11"}),
    ("archive the running logs from before september", {"run8"}),
    ("archive the logs from november but not the garden one", {"read11", "run11"}),
    ("remove the books tag from the running logs", {"run8", "run11"}),
    ("remove the garden tag from the reading logs", None),
    ("move everything with no category into work, apart from the bees one", {"pack", "wifi", "blank", "blank2", "read9", "read11", "run8", "run11", "garden11"}),
    ("could you please be so kind as to pin every note tagged travel", {"trip", "pack"}),
    ("archive everything except work stuff", {"gym", "trip", "pack", "wifi", "boiler", "bees", "blank", "blank2", "read9", "read11", "run8", "run11", "garden11"}),
    ("delete everything tagged travel except the january ones", {"trip"}),
    ("remvoe the tag books from anything older then october", {"read9", "run8"}),
    ("tag the empty ones todo", {"blank", "blank2"}),
    ("archive my notes tagged books but only the running ones", {"run8", "run11"}),
])
def test_a_set_named_as_a_person_names_it(client, logs, sentence, want):
    line, card = ask(client, sentence)
    if want is None:
        assert card is None and "garden" in line and "log" in line, line
        return
    assert card, line
    assert reached(card, logs) == want, card["label"]
    assert "new category" not in card["label"]


def test_a_followed_set_waits_for_its_confirm_and_has_one_undo(client, session, ids):  # noqa: F811
    from tessellate.core.database import Entry

    held = lambda: (session.expire_all(), {e.id: e.archived_at is not None for e in session.scalars(select(Entry))})[1]  # noqa: E731
    before = held()
    _, card = after(client, "which notes are tagged work", "archive them")
    assert held() == before
    done = run(client, card["steps"])
    assert sum(held().values()) - sum(before.values()) == 2
    run(client, done["undo"])
    assert held() == before


@pytest.mark.parametrize("no", ["nvm", "never mind", "nah leave it", "forget it"])
def test_a_typed_no_drops_the_card_that_waits(no):
    from tessellate.ai.yes_no import says

    assert says(no) == "no"


@pytest.mark.parametrize(("first", "then"), [
    ("which notes have no category", "not the important ones, delete those"),
    ("what do i know about the boiler", "delete all but the last"),
    ("show my 3 oldest notes", "delete all but the last"),
])
def test_a_follow_on_not_fully_read_plans_nothing(client, ids, first, then):  # noqa: F811
    line, card = after(client, first, then)
    assert not card and line


def test_an_exception_with_its_own_words_is_not_read_as_the_list(client, ids):  # noqa: F811
    _, card = after(client, "which notes are tagged work", "delete all notes except the ones tagged travel")
    assert not {"trip", "pack"} & reached(card, ids) and "leaving out the notes tagged travel" in card["label"]
