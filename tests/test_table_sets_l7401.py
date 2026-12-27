"""An act over the notes a phrase describes by their fields (L-chat-7401): one reader for tag, untag, move, archive,
pin and delete, a card that says how many and which, one Undo for the whole set.
Clock: Wednesday 23 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.core.database import Entry, Reminder, Space
from tessellate.core.limits import CHANGE_MAX
from tessellate.entry import manager
from tests._chat_acts import ask, run
from tests._clock import pin_clock

NOW = datetime(2026, 12, 23, 10, 0)

#: key: (text, day made, tags, category, columns set by hand)
NOTES = {
    "gym": ("# Gym log\n\nSquats and rows today, then a long run by the river.", (2026, 12, 16), ["fitness"], "Health", {"pinned": True}),
    "trip": ("# Lisbon trip\n\nBook the flights and the hotel near the harbour.", (2026, 12, 17), ["travel"], "Travel", {}),
    "pack": ("# Packing\n\nPassport, charger, trip snacks.", (2026, 1, 12), ["travel"], None, {}),
    "wifi": ("# Wifi\n\nBluegum-5G is the network name.", (2026, 1, 20), [], None, {}),
    "boiler": ("# Boiler\n\nCall the boiler man on Monday about the leak.", (2026, 11, 3), ["house"], "Home", {}),
    "bees": ("A thought about bees and rooftops", (2026, 12, 22), [], None, {}),
    "work": ("# Budget meeting\n\nWe agreed the numbers for the quarter.", (2026, 12, 2), ["work"], "Work", {}),
    "hiring": ("# Hiring plan\n\nTwo engineers and one designer.", (2025, 1, 9), ["work", "urgent"], "Work", {}),
    "blank": ("# First idea", (2026, 10, 1), [], None, {}),
    "blank2": ("# Blank page\n", (2026, 10, 2), [], None, {}),
    "private": ("# Diary\n\nPrivate thoughts from the trip.", (2026, 12, 16), ["travel", "work"], None, {"is_private": True}),
    "old": ("# Old lease\n\nThe lease ended.", (2026, 1, 5), ["work"], None, {"archived_at": datetime(2026, 2, 1)}),
}


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture()
def ids(session):
    made = {}
    for key, (text, day, tags, category, columns) in NOTES.items():
        entry = manager.create_entry(session, text)
        manager.update_entry(session, entry, tags=tags, category_name=category)
        entry.created_at = datetime(*day, 12, 0)
        for name, value in columns.items():
            setattr(entry, name, value)
        session.commit()
        made[key] = entry.id
    for text, day, priority in (("Pay rent", 24, "normal"), ("Call Anna", 26, "low"), ("Dentist", 30, "normal")):
        session.add(Reminder(text=text, due_at=datetime(2026, 12, day, 9, 0), priority=priority))
    session.commit()
    return made


def reached(card, ids) -> set[str]:
    named = {v: k for k, v in ids.items()}
    out = set()
    for step in card["steps"]:
        args = step["arguments"]
        out |= {named[i] for i in args.get("note_ids") or args.get("ids") or [args["note_id"]]}
    return out


#: (the sentence, the notes on the card, words the card's label holds)
SETS = [
    ("tag my notes from last week as recent", {"gym", "trip"}, ["2 notes", "last week", "#recent"]),
    ("tag everything I wrote last week with recent", {"gym", "trip"}, ["2 notes", "last week"]),
    ("add the tag winter to my notes from january", {"pack", "wifi"}, ["2 notes", "January", "#winter"]),
    ("add a winter tag to all notes from January", {"pack", "wifi"}, ["#winter"]),
    ("tag all untagged notes as inbox", {"bees", "blank", "blank2", "wifi"}, ["4 notes", "with no tag", "#inbox"]),
    ("move all notes with no category to Home", {"bees", "blank", "blank2", "wifi", "pack"}, ["5 notes", "with no category", "Home"]),
    ("move everything in Work to Home", {"work", "hiring"}, ["2 notes", "in Work", "to Home"]),
    ("file the untagged notes under Home", {"bees", "blank", "blank2", "wifi"}, ["4 notes"]),
    ("change the category of my notes tagged work to Projects", {"work", "hiring"}, ["Projects", "a new category"]),
    ("archive notes from January", {"pack", "wifi"}, ["Archive 2 notes from January"]),
    ("archive my notes tagged work", {"work", "hiring"}, ["2 notes tagged work"]),
    ("archive everything older than a year", {"hiring"}, ["Hiring plan"]),
    ("can you archive my notes from january please", {"pack", "wifi"}, ["2 notes"]),
    ("archve my notes from janury", {"pack", "wifi"}, ["2 notes"]),
    ("move my notes from january to the archive", {"pack", "wifi"}, ["Archive 2 notes"]),
    ("delete all empty notes", {"blank", "blank2"}, ["2 notes", "to the bin"]),
    ("put the notes with no words in the bin", {"blank", "blank2"}, ["2 notes", "to the bin"]),
    ("get rid of my empty notes", {"blank", "blank2"}, ["2 notes"]),
    ("delete my last 3 notes", {"bees", "trip", "gym"}, ["3", "newest"]),
    ("delete my trip notes from last week", {"trip"}, ["Lisbon trip"]),
    ("archive my oldest 2 notes", {"hiring", "pack"}, ["oldest"]),
    ("archive all my notes from january except the wifi note", {"pack"}, ["Packing"]),
    ("pin my notes from this week", {"bees"}, ["Favourites"]),
    ("unpin all my notes", {"gym"}, ["Favourites", "Gym log"]),
    ("add my notes from january to favourites", {"pack", "wifi"}, ["2 notes", "Favourites"]),
    ("remove the travel tag from my notes from january", {"pack"}, ["#travel", "Packing"]),
    ("remove all tags from my notes from last week", {"gym", "trip"}, ["every tag", "2 notes"]),
    ("archive my old notes", {"hiring"}, ["more than a year ago"]),
    ("archive all notes but the wifi one", {"gym", "trip", "pack", "boiler", "bees", "work", "hiring", "blank", "blank2"}, ["9 notes", "leaving out “Wifi”"]),
    ("delete all notes except the ones from december", {"pack", "wifi", "boiler", "hiring", "blank", "blank2"}, ["6 notes, leaving out the notes from December, to the bin"]),
    ("delete the note from yesterday", {"bees"}, ["the only one from yesterday, to the bin"]),
    ("delete my archived notes", {"old"}, ["Old lease"]),
    ("move my archived notes to Home", {"old"}, ["Old lease"]),
    ("unarchive my notes from january", {"old"}, ["Old lease", "from the Archive"]),
]


@pytest.mark.parametrize(("sentence", "want", "words"), SETS, ids=[s[0] for s in SETS])
def test_the_card_names_the_notes_the_phrase_describes(client, session, ids, sentence, want, words):
    line, card = ask(client, sentence)
    assert card, line
    assert reached(card, ids) == want
    for word in words:
        assert word in card["label"], card["label"]
    #: Private notes are neither touched nor counted, nor named.
    assert "Diary" not in str(card) and "private" not in line.lower()


@pytest.mark.parametrize("sentence", [
    "tag my notes from last week as recent", "move all notes with no category to Home", "archive notes from January",
    "delete all empty notes", "pin my notes from january", "unpin all my notes", "remove the travel tag from my notes from january",
    "remove all tags from my notes tagged work", "move my notes tagged work to the Side space",
])
def test_nothing_before_confirm_and_one_undo_for_the_set(client, session, ids, sentence):
    session.add(Space(id="side", name="Side"))
    session.commit()

    def state():
        session.expire_all()
        return [(e.id, sorted(manager.entry_tags(e)), e.category_id, e.archived_at is not None, e.pinned, e.is_deleted, e.workspace_id) for e in session.scalars(select(Entry).order_by(Entry.id).execution_options(include_all_spaces=True))]

    before = state()
    line, card = ask(client, sentence)
    assert card, line
    assert state() == before, "nothing is written before Confirm"
    done = run(client, card["steps"])
    assert done["ok"], done
    assert state() != before
    undone = run(client, done["undo"])
    assert undone["ok"], undone
    after = state()
    assert [(r[0], r[1], r[3], r[4], r[5], r[6]) for r in after] == [(r[0], r[1], r[3], r[4], r[5], r[6]) for r in before]


def test_a_set_with_nothing_in_it_says_so(client, ids):
    line, card = ask(client, "archive my notes from march")
    assert card is None
    assert "no note" in line.lower() and "March" in line


def test_private_notes_are_refused_in_words(client, ids):
    for sentence in ("delete my private notes", "archive all private notes"):
        line, card = ask(client, sentence)
        assert card is None and "private note" in line


def test_one_note_by_its_day_asks_when_there_are_two(client, ids):
    line, card = ask(client, "archive the note from last week")
    assert card is None and "Lisbon trip" in line and "Gym log" in line and "Which one" in line


def test_a_phrase_no_reader_knows_is_said_to_be_one(client, ids):
    line, card = ask(client, "archive notes from the zorgblat era")
    assert card is None and "could not tell which notes" in line and "zorgblat" in line


def test_what_is_so_already_is_left_out_and_said(client, session, ids):
    line, card = ask(client, "tag my notes from january as travel")
    assert reached(card, ids) == {"wifi"} and "already" in line
    line, card = ask(client, "move my notes tagged work to Work")
    assert card is None and "already" in line


def test_more_than_one_go_is_said_and_the_rest_follow(client, session):
    for n in range(CHANGE_MAX + 7):
        manager.create_entry(session, f"# Row {n}\n\nWords here.").created_at = datetime(2026, 3, 3, 9, 0)
    session.commit()
    line, card = ask(client, "tag my notes from march with spring")
    assert f"{CHANGE_MAX} of {CHANGE_MAX + 7}" in card["label"] and "again" in line
    run(client, card["steps"])
    _, card = ask(client, "tag my notes from march with spring")
    assert "7 notes" in card["label"]


def test_the_done_line_counts_a_long_run(client, session):
    for n in range(12):
        manager.create_entry(session, f"# Row {n}\n\nWords here.").created_at = datetime(2026, 3, 3, 9, 0)
    session.commit()
    _, card = ask(client, "delete my notes from march")
    done = run(client, card["steps"])
    assert "12 notes" in done["summary"] and done["summary"].count("Row ") <= 3
    assert len(done["undo"]) == 12
    run(client, done["undo"])
    session.expire_all()
    assert not session.scalars(select(Entry).where(Entry.is_deleted.is_(True))).all()


def test_every_note_is_never_deleted_and_these_is_never_every_note(client, ids):
    for sentence in ("delete all my notes", "delete everything", "delete every single note", "delete my notes"):
        line, card = ask(client, sentence)
        assert card is None, sentence
    for sentence in ("archive these notes", "archive those", "archive notes"):
        line, card = ask(client, sentence)
        assert card is None, (sentence, card)


def test_all_my_notes_may_be_archived_with_a_confirm(client, ids):
    _, card = ask(client, "archive all my notes")
    assert "all 10 notes" in card["label"].lower()
    assert reached(card, ids) == set(NOTES) - {"private", "old"}


def test_a_word_set_still_reads_the_words(client, ids):
    _, card = ask(client, "delete the notes about bees")
    assert reached(card, ids) == {"bees"}
    _, card = ask(client, "archive my trip notes")
    #: The note titled so, and not "trip snacks" in the packing list: an archive takes what a delete of the words would.
    assert reached(card, ids) == {"trip"}


@pytest.mark.parametrize("sentence", [
    "did I archive my notes from January?", "how do I tag all my notes?", "remove everything from my shopping list",
    "what did I write last week", "delete the last line of my notes",
])
def test_what_is_no_set_of_notes_is_left_alone(client, ids, sentence):
    _, card = ask(client, sentence)
    assert card is None or "note" not in card["label"].lower(), card


@pytest.mark.parametrize(("sentence", "want", "to"), [
    ("set all reminders due this week to high priority", {"Pay rent", "Call Anna"}, "high"),
    ("make my reminders for this week high priority", {"Pay rent", "Call Anna"}, "high"),
    ("mark the dentist reminder as high priority", {"Dentist"}, "high"),
    ("set the priority of the dentist reminder to low", {"Dentist"}, "low"),
    ("change all my reminders to low priority", {"Pay rent", "Dentist"}, "low"),
])
def test_reminders_take_a_priority_and_give_it_back(client, session, ids, sentence, want, to):
    held = lambda: (session.expire_all(), {r.text: r.priority for r in session.scalars(select(Reminder))})[1]  # noqa: E731
    before = held()
    line, card = ask(client, sentence)
    assert card, line
    assert held() == before
    done = run(client, card["steps"])
    assert {text for text, p in held().items() if p != before[text]} == want and all(held()[t] == to for t in want)
    assert len(done["undo"]) == 1
    run(client, done["undo"])
    assert held() == before


def test_reminders_are_cancelled_by_what_the_table_knows_of_them(client, session, ids):
    _, card = ask(client, "cancel my low priority reminders")
    assert card and len(card["steps"]) == 1 and "Call Anna" in str(card)


@pytest.mark.parametrize("sentence", ["delete all my notes made in January", "bin all my notes made in January", "delete the notes I made in January", "bin the notes i wrote in january"])
def test_deleting_what_was_made_then_is_the_act_and_not_a_diary(client, ids, sentence):
    line, card = ask(client, sentence)
    assert card, line
    assert reached(card, ids) == {"pack", "wifi"}
