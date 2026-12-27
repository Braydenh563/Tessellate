"""Flashcards, entities, note groups and revisions are tables a question is asked of (L-chat-7405)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.core.database import Document, Entity, EntityMention, Entry, EntryRevision, NoteGroup, NoteGroupMember, utcnow
from tessellate.core.database_models_review import ReviewCard
from tessellate.ai import study
from tests._clock import SUITE_NOW, pin_clock
from tests.test_chat_quiz_route_l283 import _chat

PLAN = "# Marathon plan\n\n**Q:** How far is a marathon?\n**A:** 42.2 km"


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


@pytest.fixture()
def kept(session, client):
    note = Entry(content=PLAN)
    other = Entry(content="# Soup\nBoil leeks.")
    hidden = Entry(content="**Q:** Secret question?\n**A:** yes", is_private=True)
    session.add_all([note, other, hidden])
    session.flush()
    (card,) = study.cards(PLAN)
    session.add(ReviewCard(entry_id=note.id, key=study.card_key(card), due=utcnow() - timedelta(days=1)))
    session.add(ReviewCard(entry_id=hidden.id, key="x" * 16, due=utcnow()))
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
    ("how many versions does Marathon plan have", ["2 revisions of Marathon plan"], ["42.2"]),
    ("how many revisions of marathon plan are there", ["2 revisions of Marathon plan"], ["42.2"]),
    ("list the versions of my marathon plan note", ["2 revisions of Marathon plan"], ["42.2"]),
    ("how many versions does Soup have", ["no revisions of Soup"], ["leeks"]),
    ("how many flashcards does Marathon plan have", ["1 flashcard in Marathon plan"], ["Peru"]),
    ("show Marathon plan's flashcards", ["How far is a marathon"], ["Peru"]),
    ("how many flashcards are in Capitals", ["1 flashcard in Capitals"], ["marathon"]),
    ("how many notes are in the race prep group", ["1 note in Race prep"], ["Soup"]),
    ("which notes are in no group", ["Soup"], ["Marathon"]),
])
def test_a_new_kind_is_counted_and_listed(kept, question, said, unsaid):
    text = _chat(kept, question)["text"]
    for one in said:
        assert one in text, text
    for one in unsaid:
        assert one not in text, text


def test_a_model_turns_note_cards_show_words_not_markdown(kept, session):
    from tessellate.api import chat_layout
    from tessellate.repo import notes

    ids = [n.id for n in session.query(Entry).filter(Entry.is_private.is_(False)).all()]
    assert len(ids) == 2 and all(notes.find(session, i) for i in ids)
    (first, *_) = [c for c in chat_layout._cards_of(session, ids)["items"] if c["title"] == "Marathon plan"]
    assert first["snippet"] == "Q: How far is a marathon? A: 42.2 km"


def test_a_card_is_quoted_and_two_versions_of_one_note_are_only_counted(kept):
    """A question's own mark ran into the full stop ("a marathon?."), and versions were listed as one name twice."""
    cards = _chat(kept, "how many flashcards does Marathon plan have")["text"]
    assert "“" in cards and "?." not in cards, cards
    assert "They are" not in _chat(kept, "how many versions does Marathon plan have")["text"]


def test_a_tag_links_to_its_notes_whatever_it_is_called(session):
    from tessellate.ai import query_kinds

    session.add(Entry(content="Paint", tags='["to do (home)"]'))
    session.commit()
    assert [r["_open"] for r in query_kinds.book(session, utcnow()).rows("tag")] == ["#/notes?tag=to%20do%20%28home%29"]


def test_the_times_a_note_was_edited_are_its_own_edits(client):
    """Edited in the app, not by rows put in the table: "2" was read out of the year in "since 27 December 2026"."""
    note = client.post("/entries", json={"content": "# Marathon plan\nRun."}).json()
    for far in ("ten", "twenty"):
        assert client.put(f"/entries/{note['id']}", json={"content": f"# Marathon plan\nRun {far} kilometres."}).status_code == 200
    text = _chat(client, "how many times has Marathon plan been edited")["text"]
    assert "twice" in text or "2 times" in text, text
