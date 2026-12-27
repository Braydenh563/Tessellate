"""Orders in chat with no model, compared over the whole database: a card changes only what it names, and Undo gives
back exactly what was there, dates and tag order included. None: it asks, draws no card and changes nothing."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import inspect, text

from tessellate.core import vault
from tessellate.core.database import Entry
from tessellate.entry import manager
from tests._chat_acts import ask, run
from tests._clock import pin_clock

NOW = datetime(2026, 12, 23, 10, 0)
#: key: (text, tags, category). "private" and "binned" are never counted and never changed.
NOTES = {
    "log": ("# Gym log\n\nsquats", ["gym", "running", "work"], "Health"),
    "plan": ("# Gym plan\n\nrun", ["work", "gym"], None),
    "meet": ("# Meeting notes\n\ntalk", ["gym", "travel", "work"], None),
    "leg": ("# Leg day\n\nlunges", ["gym"], None),
    "shop": ("# Workshop\n\nnot a gym, a workshop", [], None),
    "travel": ("# Travel\n\nbags", ["travel", "urgent"], None),
    "trips": ("# Travel plans\n\nflights", [], "Travel"),
    "soup": ("# Soup recipe\n\nleeks", ["recipe", "dinner"], "Recipes"),
    "desk": ("# Desk\n\ntidy it", ["urgent"], "Work"),
    "private": ("# Secret\n\ngym travel", ["travel", "gym", "work", "recipe"], None),
    "binned": ("# Old gym\n\ngym travel", ["travel", "gym", "work"], None),
}
OPEN = set(NOTES) - {"private", "binned"}
GYM = {"log", "plan", "meet", "leg"}
#: Tables a write adds its own history to; everything else must be exactly as it was.
HISTORY = ("audit", "event", "revision", "log", "action", "fts", "embedding", "chunk", "consent", "lesson", "_config", "_data", "_docsize", "_idx", "_content")
#: Counts a note being read into an answer, asked for or not: not a change to the note.
COUNTED = ("access_count", "last_accessed_at")

ORDERS = [
    *[(o, GYM - {"meet"}) for o in (
        "delete all my gym notes (not the meeting ones)", "delete all my gym notes, not the meeting ones)",
        "delete all my gym notes apart from the meeting ones)", "delete all my gym notes (apart from the meeting ones)",
        "delete all my gym notes [not the meeting ones]", "delete all my gym notes (not the meeting ones).",
        "delete all my gym notes, not the meeting ones.)", "delete all my gym notes except the meeting ones!)",
        "archive all my gym notes (not the meeting ones)", "pin all my gym notes (not the meeting ones)",
    )],
    *[(o, GYM - {"leg"}) for o in (
        "delete all my gym notes (except Leg day)", "delete all my gym notes except Leg day.", "delete all my gym notes, except Leg day)",
        "delete all my gym notes (but not Leg day)", "delete all my gym notes (leave out Leg day)", "delete all my gym notes (keep Leg day)",
        'delete all my gym notes (except "Leg day")', "tag all my gym notes as old (except Leg day)",
    )],
    ("delete all my gym notes (not the zorgblat ones)", None),
    ("delete all my gym notes except zorgblat)", None),
    ("delete all my gym notes apart from the recipe ones)", None),
    ("delete all my gym notes except the recipe ones", None),
    ("delete all my gym notes except the pinned ones", None),
    ("archive all my gym notes but not the travel plans one", None),
    ("delete all my gym notes", GYM),
    ("archive all my gym notes", GYM),
    ("pin all my gym notes", None),
    ("delete my gym notes", GYM),
    ("delete my gym notes or my work notes", None),
    ("delete my gym notes and my recipe notes", GYM),  # takes the first, and says the second is not done
    ("archive my gym notes or my travel notes", None),
    ("delete all notes titled Travel", {"travel"}),
    ("delete all notes called Travel", {"travel"}),
    ("delete all notes named Travel plans", {"trips"}),
    ("archive all notes titled Travel", {"travel"}),
    ("delete all notes titled Zorgblat", None),
    ("remove the tag travel", {"meet", "travel"}),
    ("remove the tag gym", GYM),
    ("remove the tag work", {"log", "plan", "meet"}),
    ("delete tag recipe", {"soup"}),
    ("delete the tag urgent", {"travel", "desk"}),
    ("remove the tag zorgblat", None),
    ("untag running from my gym notes", {"log"}),
    ("remove the running tag from my gym notes", {"log"}),
    ("remove the work tag from my gym notes", {"log", "plan", "meet"}),
    ("untag travel from my gym notes", {"meet"}),
    ("untag zorgblat from my gym notes", None),
    ("remove the recipe tag from my gym notes", None),
    ("remove all tags from my recipe notes", {"soup"}),
    ("remove all the tags from my recipe notes", {"soup"}),
    ("remove all of the tags from my recipe notes", {"soup"}),
    ("remove every tag from my gym notes", GYM),
    ("remove all tags from my gym notes", GYM),
    ("untag all tags from my gym notes", GYM),
    ("untag all my gym notes", GYM),
    ("remove all tags from the soup recipe note", {"soup"}),
    ("untag running from the gym log note", {"log"}),
    ("untag running from the leg day note", None),
    ("tag my gym notes with work", {"leg"}),
    ("tag all my gym notes as old", GYM),
    ("move all my gym notes to Projects", GYM),
    ("delete the gym log note", {"log"}),
    ("delete all notes except the gym ones", OPEN - GYM),
    ("delete my work notes", {"desk"}),
    ("delete everything", None),
    ("delete all notes", None),
    ("delete all my private notes", None),
]


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(vault, "key", lambda: bytes(32))  # unlocked, so only the act keeps off the private note


@pytest.fixture()
def ids(session):
    made = {}
    for key, (body, tags, category) in NOTES.items():
        entry = manager.create_entry(session, body)
        manager.update_entry(session, entry, tags=tags, category_name=category)
        made[key] = entry.id
    session.get(Entry, made["private"]).is_private = True
    session.commit()
    manager.soft_delete_entry(session, session.get(Entry, made["binned"]))
    session.execute(text("UPDATE entries SET updated_at = '2026-11-01 09:00:00.000000', edited_at = NULL, user_filed = 0"))
    session.commit()
    return made


def _database(session) -> dict[str, list[tuple]]:
    session.expire_all()
    names = [n for n in inspect(session.get_bind()).get_table_names() if not any(part in n for part in HISTORY)]
    out = {}
    for n in names:
        rows = session.execute(text(f'SELECT * FROM "{n}"')).mappings()
        out[n] = sorted((tuple(None if k in COUNTED else v for k, v in row.items()) for row in rows), key=repr)
    return out


def _changed(session, before, after, ids) -> set[str]:
    columns = [c[1] for c in session.execute(text("PRAGMA table_info(entries)"))]
    then, now = ({row[columns.index("id")]: row for row in state["entries"]} for state in (before, after))
    assert then.keys() == now.keys(), "no note is made or lost"
    return {key for key, i in ids.items() if then[i] != now[i]}


@pytest.mark.parametrize(("order", "want"), ORDERS, ids=[o for o, _ in ORDERS])
def test_an_order_changes_only_its_card_and_undo_gives_it_all_back(client, session, ids, order, want):
    before = _database(session)
    line, card = ask(client, order)
    assert _database(session) == before, "nothing changes without a confirm"
    if want is None:
        assert not card and line, card and card["label"]
        return
    assert card, line
    done = run(client, card["steps"])
    assert done["ok"], done
    after = _database(session)
    assert _changed(session, before, after, ids) == want, (card["label"], done["summary"])
    assert not card["items"] or len(card["items"]) == len(want), card["items"]
    assert run(client, done["undo"])["ok"]
    undone = _database(session)
    assert [n for n in before if before[n] != undone[n]] == [], "Undo left these tables changed"


@pytest.mark.parametrize("order", ["should I delete all my gym notes?", "should I archive all my gym notes?", "if I deleted my gym notes what would I lose"])
def test_advice_counts_what_the_card_would(client, ids, order):
    line, card = ask(client, order)
    assert not card and f"It would be {len(GYM)} notes" in line, line


def test_two_sets_in_one_order_are_asked_about_by_name(client, ids):
    line, _ = ask(client, "delete my gym notes or my work notes")
    assert "gym notes" in line and "work notes" in line and "one at a time" in line, line


@pytest.mark.parametrize(("order", "said"), [
    ("untag running from my gym notes", "1 note"),
    ("remove the work tag from my gym notes", "3 notes"),
])
def test_an_untag_says_what_will_change_and_what_did(client, ids, order, said):
    _, card = ask(client, order)
    assert said in card["label"], card["label"]
    assert said in run(client, card["steps"])["summary"]


def test_an_untag_nothing_has_says_so(client, ids):
    line, card = ask(client, "untag zorgblat from my gym notes")
    assert not card and "#zorgblat" in line, line


def test_a_tag_delete_card_counts_no_private_or_binned_note(client, ids):
    _, card = ask(client, "remove the tag gym")
    assert f"from {len(GYM)} notes" in card["label"], card["label"]
