"""Flashcards, entities, note groups and revisions are tables a question is asked of (L-chat-7405)."""

from __future__ import annotations

from datetime import timedelta
from itertools import count

import pytest

from tessellate.core.database import AuditLog, Document, Entity, EntityMention, Entry, EntryRevision, NoteGroup, NoteGroupMember
from tessellate.core.database_models_review import ReviewCard
from tessellate.ai import study
from tessellate.core import database
from tests._clock import SUITE_NOW, pin_clock
from tests.test_chat_quiz_route_l283 import _chat

PLAN = "# Marathon plan\n\n**Q:** How far is a marathon?\n**A:** 42.2 km"


@pytest.fixture(autouse=True)
def _pinned(monkeypatch):
    #: Moving, not still: an edit is told from the writing by when it was.
    seconds = count()
    pin_clock(monkeypatch, lambda: SUITE_NOW + timedelta(seconds=next(seconds)))


@pytest.fixture()
def kept(session, client):
    note = Entry(content=PLAN)
    other = Entry(content="# Soup\nBoil leeks.")
    hidden = Entry(content="**Q:** Secret question?\n**A:** yes", is_private=True)
    session.add_all([note, other, hidden])
    session.flush()
    (card,) = study.cards(PLAN)
    session.add(ReviewCard(entry_id=note.id, key=study.card_key(card), due=database.utcnow() - timedelta(days=1)))
    session.add(ReviewCard(entry_id=hidden.id, key="x" * 16, due=database.utcnow()))
    session.add(Document(title="Flashcards: Capitals", content="# Flashcards: Capitals\n\n**Q:** Capital of Peru?\n**A:** Lima\n",
                         properties='{"study": {"kind": "deck", "retake": "", "cards": 1, "notes": []}}'))
    ana = Entity(name="Ana", kind="person")
    oslo = Entity(name="Oslo", kind="place")
    unseen = Entity(name="Zed", kind="person")
    session.add_all([ana, oslo, unseen])
    session.flush()
    session.add_all([EntityMention(entity_id=ana.id, entry_id=note.id), EntityMention(entity_id=oslo.id, entry_id=other.id),
                     EntityMention(entity_id=unseen.id, entry_id=hidden.id)])
    group = NoteGroup(name="Race prep")
    session.add(group)
    session.flush()
    session.add(NoteGroupMember(group_id=group.id, entry_id=note.id))
    session.add_all([EntryRevision(entry_id=note.id, content="old one"), EntryRevision(entry_id=note.id, content="old two"),
                     EntryRevision(entry_id=hidden.id, content="secret")])
    #: An edit writes both in the app: the version kept, and the record the history is read from.
    session.add_all([AuditLog(entity_type="entry", entity_id=note.id, action="edited", payload={"before": {"content": old}, "after": {"content": new}})
                     for old, new in (("old one", "old two"), ("old two", PLAN))])
    session.commit()
    return client


@pytest.mark.parametrize(("question", "said", "unsaid"), [
    ("list my flashcards", ["How far is a marathon", "Capital of Peru"], ["Secret"]),
    ("how many flashcards do I have", ["2 flashcards"], []),
    ("flashcards due today", ["How far is a marathon"], ["Secret"]),
    ("list the entities", ["Ana", "Oslo"], ["Zed"]),
    ("how many entities are there", ["2 entities"], []),
    ("how many people are in my notes", ["1 person"], ["2 notes"]),
    ("how many people do my notes mention", ["1"], ["2 notes"]),
    ("how many people are in my contacts", ["contact"], ["person"]),
    ("how many note groups do I have", ["1 note group"], []),
    ("list my note groups", ["Race prep"], []),
    ("how many revisions do I have", ["2 revisions"], []),
    ("how many versions does Marathon plan have", ["2"], ["no "]),
    ("how many times has Marathon plan been edited", ["edited", "twice"], ["never", "has no changed"]),
])
def test_a_new_kind_is_counted_and_listed(kept, question, said, unsaid):
    text = _chat(kept, question)["text"]
    for one in said:
        assert one in text, text
    for one in unsaid:
        assert one not in text, text


def test_the_times_a_note_was_edited_are_its_own_edits(client):
    """Edited in the app, not by rows put in the table: "2" was read out of the year in "since 27 December 2026"."""
    note = client.post("/entries", json={"content": "# Marathon plan\nRun."}).json()
    for far in ("ten", "twenty"):
        assert client.put(f"/entries/{note['id']}", json={"content": f"# Marathon plan\nRun {far} kilometres."}).status_code == 200
    text = _chat(client, "how many times has Marathon plan been edited")["text"]
    assert "twice" in text or "2 times" in text, text
