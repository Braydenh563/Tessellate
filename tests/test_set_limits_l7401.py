"""A limit in the sentence of an act is read or asked about, never dropped (L-chat-7401, the review of 2026-12-27).

The class: "only if", "but not", "all but one of". The words that narrow an act used to end up in a new category's name,
turn the set inside out, or go nowhere. Each sentence here is run and the notebook compared after, so a card with fine
words and the wrong notes fails."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.ai import set_limits, table_sets
from tessellate.core.database import Category, Entry
from tests._chat_acts import ask, note, remind, run
from tests._clock import pin_clock

NOW = datetime(2026, 12, 23, 10)
#: key: (content, made, category, tags)
BOOK = {
    "lisbon": ("Lisbon hotel\nNear the river.", datetime(2026, 9, 2), "Travel", ["travel"]),
    "flights": ("Lisbon flights\nSeat 14.", datetime(2026, 9, 9), "Travel", ["travel"]),
    "kyoto": ("Kyoto temples\nGo early.", datetime(2026, 11, 3), "Travel", ["travel"]),
    "hiring": ("Hiring plan\nTwo engineers.", datetime(2026, 10, 5), "Work", []),
    "budget": ("Budget draft\nThe numbers.", datetime(2026, 11, 20), "Work", []),
    "retro": ("Team retro\nWhat went well.", datetime(2026, 12, 11), "Work", []),
    "bread": ("Bread\nFlour, water, salt.", datetime(2026, 7, 1), "Kitchen", ["recipe"]),
    "soup": ("Soup\nBoil leeks.", datetime(2026, 8, 1), "Kitchen", ["recipe"]),
    "curry": ("Curry\nFry the onions.", datetime(2026, 10, 1), "Kitchen", ["recipe"]),
    "log1": ("Reading log 1\nA chapter.", datetime(2026, 10, 2), "Home", []),
    "log2": ("Reading log 2\nA chapter.", datetime(2026, 11, 2), "Home", []),
    "log3": ("Reading log 3\nA chapter.", datetime(2026, 12, 2), "Home", []),
    "wifi": ("Wifi\nThe password is Bluegum.", datetime(2026, 5, 2), "Home", []),
    "dentist": ("Dentist\nAsk about the crown.", datetime(2026, 5, 3), "Home", []),
}


@pytest.fixture
def book(client, session, monkeypatch) -> dict[int, str]:
    pin_clock(monkeypatch, NOW)
    keys, places = {}, {}
    for key, (content, made, category, tags) in BOOK.items():
        keys[note(client, content, *tags)] = key
        places[key] = category
    held = {name: Category(name=name) for name in dict.fromkeys(places.values())}
    session.add_all(held.values())
    session.flush()
    for i, key in keys.items():
        entry = session.get(Entry, i)
        entry.category_id, entry.created_at, entry.updated_at = held[places[key]].id, BOOK[key][1], BOOK[key][1]
        entry.pinned = key == "hiring"
    session.commit()
    return keys


def _state(session) -> dict:  # noqa: ANN001
    session.expire_all()
    return {e.id: (e.is_deleted, e.archived_at, e.pinned, e.tags, e.category_id) for e in session.scalars(select(Entry))}


def _changed(client, session, book, sentence: str) -> set[str] | None:  # noqa: ANN001
    """The notes an act changed once confirmed, or None when it asked."""
    before, (line, card) = _state(session), ask(client, sentence)
    if card is None:
        assert _state(session) == before, line
        return None
    done, after = run(client, card["steps"]), _state(session)
    run(client, done["undo"])
    assert _state(session) == before, "Undo gives it all back"
    return {book[i] for i in after if after[i] != before[i]}


@pytest.mark.parametrize("sentence", [
    "delete all but one of my work notes", "delete everything but one of the travel notes", "delete all except one of my work notes", "remove all but one of the reading logs",
    "archive all but one of my travel notes", "tag all but two of my work notes as old", "move all but one of my recipe notes to Attic", "delete my work notes but only some",
    "tag my work notes as old the hiring one", "delete my work notes except zorgblat", "move my work notes to Attic whichever is best", "delete my recipe notes as long as zorgblat",
    "delete the wifi note but only if it is old", "move the wifi note to Attic unless it is raining",
])
def test_a_limit_nobody_read_plans_nothing(client, session, book, sentence) -> None:
    assert _changed(client, session, book, sentence) is None


@pytest.mark.parametrize(("sentence", "want"), [
    ("delete all but the pinned one of my work notes", "budget retro"),
    ("remove all but the newest of the reading logs", "log1 log2"),
    ("move my travel notes to Attic but only if they are about lisbon", "lisbon flights"),
    ("file my recipes under Food apart from bread", "soup curry"),
    ("move my recipes to Food except bread", "soup curry"),
    ("move my recipe notes to Food but not bread", "soup curry"),
    ("tag my recipes as old except bread", "soup curry"),
    ("move my recipe notes to Food but don't move the bread one", "soup curry"),
    ("move my work notes to Attic but never the hiring plan", "budget retro"),
    ("move my work notes to Attic only the newest", "retro"),
    ("move my work notes to Attic if they are from december", "retro"),
    ("delete my work notes unless they are pinned", "budget retro"),
    ("tag my work notes, leaving out the hiring plan, as old", "budget retro"),
    ("delete my work notes if possible", "hiring budget retro"),
    ("delete the wifi note, I don't need it any more", "wifi"),
])
def test_a_limit_that_reads_is_kept(client, session, book, sentence, want) -> None:
    assert _changed(client, session, book, sentence) == set(want.split())


def test_no_category_is_named_after_a_limit(client, session, book) -> None:
    for sentence in ("move my travel notes to Home but only if they are about lisbon", "move the wifi note to Attic unless it is raining"):
        _changed(client, session, book, sentence)
    assert not [name for name in session.scalars(select(Category.name)) if set_limits.first(name)]


@pytest.mark.parametrize("sentence", ["move the dentist reminder to friday unless it is raining", "delete my reminders but not the dentist one", "move my reminders to friday except the dentist one"])
def test_a_reminder_act_keeps_its_limits_too(client, book, sentence) -> None:
    remind(client, "remind me to call the dentist tomorrow at 9am")
    line, card = ask(client, sentence)
    assert card is None and "I did not understand" in line, line


def test_the_one_of_a_list_of_reminders_is_the_reminder(client, book) -> None:
    remind(client, "remind me to call the dentist tomorrow at 9am")
    listed, _ = ask(client, "list my reminders")
    line, card = ask(client, "delete the dentist one", [{"question": "list my reminders", "answer": listed}])
    assert card and "reminder" in card["label"], line


def test_the_words_nobody_read_are_said_back() -> None:
    assert set_limits.first("Home but only if it rains") == "but only if it rains"
    assert set_limits.first("Never say never", ["Never say never"]) == ""
    assert set_limits.dropped("delete my notes except bread", "delete my notes") == "except bread"
    assert set_limits.in_sentence("please snooze it for just an hour if you can", ()) == ""


@pytest.mark.parametrize("misread", [("my home notes", "", False), ("all", "my work notes", False), ("my travel notes", "", False)])
@pytest.mark.parametrize("sentence", ["delete my work notes", "delete all but the newest of my work notes", "tag the work notes except the hiring plan as old"])
def test_a_misreading_never_reaches_past_the_kind_named(client, session, book, monkeypatch, sentence, misread) -> None:
    """The notes themselves are looked at, whatever the reader made of the words: here it is made to read them wrong."""
    monkeypatch.setattr(table_sets, "_cut", lambda phrase: misread)
    line, card = ask(client, sentence)
    assert card is None and "more than your work notes" in line, line
