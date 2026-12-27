"""One table: an order over many notes, and the exact set of notes it may touch (or None: it asks and draws nothing).
Each card is confirmed and undone, and the database read before and after. Clock: 23 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select

from tessellate.core.database import Category, Entry
from tessellate.entry import manager
from tests._chat_acts import ask, run
from tests._clock import pin_clock

NOW = datetime(2026, 12, 23, 10, 0)

#: key: (text, tags, category)
NOTES = {
    "trip": ("# Lisbon trip notes\n\nflights", ["travel"], "Travel"),
    "wifi": ("# Wifi\n\nBluegum-5G", [], None),
    "log": ("# Gym log\n\nsquats", ["meeting", "urgent", "work"], "Health"),
    "plan": ("# Gym plan\n\nrun", ["work", "release"], None),
    "salt": ("# Salt and pepper\n\nrecipe", [], None),
    "meet1": ("# Meeting notes\n\nfirst", ["work"], "Work"),
    "meet2": ("# Meeting notes\n\nsecond", [], "Travel"),
    "never": ('# "Never let me go" poster\n\nlanding', [], None),
}
ALL = set(NOTES)


def but(*kept):
    return ALL - set(kept)


ORDERS = [
    *[(f"delete all notes {w} {q}", but(*kept)) for w in ("except", "but", "but not", "other than", "apart from", "excluding")
      for q, kept in (('"wifi"', ["wifi"]), ('"gym log"', ["log"]), ('"salt and pepper"', ["salt"]))],
    ('delete all notes except the "wifi" one', but("wifi")),
    ('delete all notes except "lisbon trip notes"', but("trip")),
    ("delete all notes except lisbon trip notes", but("trip")),
    ('delete all notes except "wifi" and "gym log"', but("wifi", "log")),
    ('delete all notes except "salt and pepper" and "wifi"', but("salt", "wifi")),
    ('delete all notes except wifi, "gym plan" and the gym log', but("wifi", "plan", "log")),
    ('archive all notes except "wifi"', but("wifi")),
    ('tag all notes except "wifi" as safe', but("wifi")),
    ('pin all notes except "wifi"', but("wifi")),
    ('move all notes except "wifi" to Projects', but("wifi")),
    ('delete all notes except "zorgblat"', None),
    ('delete all notes except "wifi" and "zorgblat"', None),
    ('delete all notes except "wifi" from last week', None),
    ("delete all notes except wifi", but("wifi")),
    ("delete all notes except salt and pepper", but("salt")),
    ("delete all notes except the gym ones", but("log", "plan")),
    ("delete all notes without the gym log", but("log")),
    ("delete all notes not including wifi", but("wifi")),
    ("delete all notes but keep wifi", but("wifi")),
    ("delete all notes, not the wifi one", but("wifi")),
    ("delete all notes except those tagged work", but("log", "plan", "meet1")),
    ("delete all notes except zorgblat", None),
    ("delete notes without the travel tag", but("trip")),
    ("delete notes without the tag travel", but("trip")),
    ("tag notes without the travel tag as home", but("trip")),
    ("tag notes without the work tag as home", but("log", "plan", "meet1")),
    ("archive notes without the work tag", but("log", "plan", "meet1")),
    ("delete notes not tagged travel", but("trip")),
    ("pin the never let me go poster note", {"never"}),
    ("untag everything tagged work", {"log", "plan", "meet1"}),
    ("untag all notes tagged travel", {"trip"}),
    ("delete both gym notes", {"log", "plan"}),
    ("delete the 2 gym notes", {"log", "plan"}),
    ("delete the two meeting notes", {"meet1", "meet2"}),
    ("delete both meeting notes", {"meet1", "meet2"}),
    ("archive the 2 gym notes", {"log", "plan"}),
    ("delete the 5 gym notes", None),
    ("delete the 5 travel notes", None),
    ("delete the 3 gym notes", None),
    ('delete the "wifi" note', {"wifi"}),
    ("delete the gym log note", {"log"}),
    ("delete all notes except wifi and the gym log", but("wifi", "log")),
    ('delete all notes except “wifi”', but("wifi")),
    ('delete everything except "wifi"', but("wifi")),
    ('delete all my notes except "gym log" please', but("log")),
    ('archive everything but "salt and pepper"', but("salt")),
    ("delete all notes except travel", but("trip", "meet2")),
    ("delete all notes except work", but("log", "plan", "meet1")),
    ("delete all notes except the ones tagged work", but("log", "plan", "meet1")),
    ("delete all notes but not the ones tagged travel", but("trip")),
    ("delete all notes other than health", but("log")),
    ("delete all notes, but not wifi", but("wifi")),
    ("delete all notes apart from wifi and salt and pepper", but("wifi", "salt")),
    ("delete all notes unless tagged work", but("log", "plan", "meet1")),
    ("delete all notes bar wifi", but("wifi")),
    ("delete all notes, leave the wifi one", but("wifi")),
    ("delete all notes except wifi or zorgblat", None),
    ("delete all notes except the important ones", None),
    ("delete all notes except some", None),
    ("delete all notes except a gym one", None),
    ("pin all notes without the work tag", but("log", "plan", "meet1")),
    ("move all notes without the travel tag to Projects", but("trip")),
    ("delete notes without the health category", None),
    #: "Work notes" is the notes filed in Work, as the same words list them; the card says so.
    ("delete my work notes", {"meet1"}),
    ("untag all my work notes", {"meet1"}),
    ("remove the work tag from the gym notes", {"log", "plan"}),
    ("remove all tags from all my notes", {"trip", "log", "plan", "meet1"}),
    ("delete the two gym logs", None),
    ("delete the 4 gym notes", None),
    ("delete all empty notes", None),
    ("archive both travel notes", {"trip", "meet2"}),
    ("delete everything", None),
    ("delete all notes", None),
    ("delete all notes except", None),
    ("tag my notes tagged work as old", {"log", "plan", "meet1"}),
    ("untag my notes tagged work", {"log", "plan", "meet1"}),
    ("archive my notes tagged work but not urgent", {"plan", "meet1"}),
    ("delete my notes tagged work except the gym log", {"plan", "meet1"}),
    ('delete my notes tagged work except "gym plan"', {"log", "meet1"}),
    ("delete all notes except meeting notes", but("meet1", "meet2", "log")),  # unquoted keeps all it could mean
    ('delete all notes except "meeting notes"', but("meet1", "meet2")),
    ('delete all notes except "meeting"', but("meet1", "meet2", "log")),
]


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture()
def ids(session):
    made = {}
    for key, (text, tags, category) in NOTES.items():
        entry = manager.create_entry(session, text)
        manager.update_entry(session, entry, tags=tags, category_name=category)
        entry.edited_at, entry.user_filed = None, False
        session.commit()
        made[key] = entry.id
    return made


def _state(session):
    session.expire_all()
    rows = session.scalars(select(Entry).order_by(Entry.id)).all()
    held = {e.id: (e.tags, e.category_id, e.pinned, e.archived_at is not None, bool(e.is_deleted), e.edited_at, e.user_filed) for e in rows}
    return held, sorted(c.name for c in session.scalars(select(Category)))


@pytest.mark.parametrize(("order", "want"), ORDERS, ids=[o for o, _ in ORDERS])
def test_an_order_touches_exactly_its_notes_and_undo_leaves_no_trace(client, session, ids, order, want):
    before = _state(session)
    line, card = ask(client, order)
    assert _state(session) == before, "nothing changes without a confirm"
    if want is None:
        assert not card and line, card and card["label"]
        return
    assert card, line
    done = run(client, card["steps"])
    assert done["ok"], done
    after = _state(session)
    named = {v: k for k, v in ids.items()}
    assert {named[i] for i in named if before[0][i][:5] != after[0][i][:5]} == want, card["label"]
    assert run(client, done["undo"])["ok"]
    assert _state(session) == before


def test_untag_of_a_tag_takes_only_that_tag_off(client, session, ids):
    _, card = ask(client, "untag everything tagged work")
    run(client, card["steps"])
    session.expire_all()
    assert session.get(Entry, ids["log"]).tags == '["meeting", "urgent"]'
