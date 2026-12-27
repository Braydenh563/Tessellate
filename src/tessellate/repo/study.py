"""The study documents (quizzes and flashcard decks kept in the Library, L-chat-285): the reads and the one
add behind `entry/study_sets.py`. They are `Document` rows marked in `properties`; see `repo/documents.py` for
the rows themselves and `repo/__init__.py` for the rules every repository keeps (flush, never commit)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from tessellate.core.database import Document, Entry


#: What a study set is marked as; `entry.study_sets.KINDS` names them for people.
SET_KINDS = ("quiz", "deck")


def record_of(properties: str | None) -> dict | None:
    """The study record a document's properties carry, or None for a plain document."""
    try:
        found = json.loads(properties or "{}").get("study")
    except (ValueError, TypeError, AttributeError):
        return None
    return found if isinstance(found, dict) and found.get("kind") in SET_KINDS else None


def marked_rows(session: Session, *, live_only: bool = True):
    """Documents whose properties mention a study record; the caller keeps the ones that really are."""
    from tessellate.entry.bin import including_binned  # noqa: PLC0415  # as `documents.get_any`: the bin reads this layer

    query = select(Document).where(Document.properties.like("%study%"))
    if live_only:
        return session.scalars(query.where(Document.deleted_at.is_(None))).all()
    #: The session leaves the binned out of every read that does not ask for them.
    with including_binned(session):
        return session.scalars(query).all()


def all_open(session: Session, note_ids: list[int]) -> bool:
    """Whether every one of these notes can still be read and none is private (a set made from them may be named)."""
    ids = set(note_ids)
    if not ids:
        return True
    return session.scalar(select(func.count(Entry.id)).where(Entry.id.in_(ids), Entry.is_private.is_(False))) == len(ids)


def any_private(session: Session, note_ids: list[int]) -> bool:
    """Whether one of these notes is private. A note since deleted for good is not: a set it was shut with is sealed already."""
    return bool(note_ids) and session.scalar(select(Entry.id).where(Entry.id.in_(set(note_ids)), Entry.is_private.is_(True)).limit(1)) is not None


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", (text or "").casefold()))


#: Words a card's question shares with any note, so they say nothing of its source.
_ASKING_WORDS = frozenset("what when where which does this that with from your have there their about blank".split())


def _private_ids(session: Session) -> set[int]:
    """In every space: a set may be kept in another space than its note."""
    return {row[0] for row in session.connection().execute(text("SELECT id FROM entries WHERE is_private = 1"))}


def private_texts(session: Session) -> list[tuple[int, str]]:
    """Each private note's id and its text as stored (sealed)."""
    return [tuple(row) for row in session.connection().execute(text("SELECT id, content FROM entries WHERE is_private = 1"))]


def _cards(content: str) -> list[tuple[str, str]]:
    lines = (content or "").splitlines()
    return [(_plain(q[6:]), _plain(a[6:])) for q, a in zip(lines, lines[1:], strict=False) if q.startswith("**Q:**") and a.startswith("**A:**")]


def _held_in(card: tuple[str, str], texts: list[str]) -> bool:
    """Whether one open note has the card's answer and at least half of its question's telling words."""
    question, answer = card
    words = {w for w in question.split() if len(w) > 3 and w not in _ASKING_WORDS}
    return any(f" {answer} " in t and 2 * sum(f" {w} " in t for w in words) >= len(words) for t in texts)


def came_from(record: dict, content: str, entry_id: int, text: str | None) -> bool:
    """Whether a set was made from this note: by the ids it kept, else by its cards' words being in the note."""
    ids = record.get("notes")
    if ids is not None:
        return entry_id in ids
    held = [f" {_plain(text)} "]
    return bool(text) and any(_held_in(card, held) for card in _cards(content))


def sources_of(session: Session, contents: list[str]) -> list[list[int]]:
    """For each saved set's text, the ids of the readable notes that hold one of its cards. Binned notes too: one can
    come back and be made private."""
    if not contents:
        return []
    #: By the first word of its answer, so a note is asked only about the cards it could hold.
    cards: dict[str, list[tuple[int, tuple[str, str]]]] = {}
    for at, content in enumerate(contents):
        for card in _cards(content):
            cards.setdefault(card[1].partition(" ")[0], []).append((at, card))
    found: list[list[int]] = [[] for _ in contents]
    for entry_id, content in session.connection().execute(text("SELECT id, content FROM entries WHERE is_private = 0")):
        plain = _plain(content)
        held, asked = [f" {plain} "], cards.keys() & {"", *plain.split()}
        for at in {at for word in asked for at, card in cards[word] if _held_in(card, held)}:
            found[at].append(entry_id)
    return found


def open_sources(session: Session) -> Callable[[Document], bool]:
    """A test of whether a saved set may still show its questions (L-chat-3668): no note it was made from
    is private. A set saved before the note ids were kept has its source found by its cards' words:
    while some note is private (its text is sealed, so it cannot be searched), every card must be in an open note."""
    sealed = _private_ids(session)
    texts: list[str] = []

    def shown(doc: Document) -> bool:
        ids = (record_of(doc.properties) or {}).get("notes")
        if ids is not None:
            return sealed.isdisjoint(ids)
        if not sealed:
            return True
        if not texts:
            found = session.scalars(select(Entry.content).where(Entry.is_private.is_(False), Entry.is_deleted.is_(False)))
            texts.extend(f" {_plain(t)} " for t in found)
        cards = _cards(doc.content)
        return bool(cards) and all(_held_in(c, texts) for c in cards)

    return shown


def held_ids(session: Session, among: set[int]) -> set[int]:
    """Which of these documents, the binned too, are saved sets that may not be shown. Nothing is held while no note is private."""
    if not among or not _private_ids(session):
        return set()
    shown = open_sources(session)
    return {d.id for d in marked_rows(session, live_only=False) if d.id in among and record_of(d.properties) and not shown(d)}


def add(session: Session, title: str) -> Document:
    """A new markdown document with this title, in the session."""
    doc = Document(title=title, file_type="md")
    session.add(doc)
    return doc


def plain_document_count(session: Session) -> int:
    """How many documents are documents, less the quizzes and decks kept as study sets: Chat's "how many
    documents" counts as the Library does (L-chat-758), not every row the Library keeps a set in."""
    total = session.scalar(select(func.count(Document.id))) or 0
    return total - sum(1 for d in marked_rows(session, live_only=False) if record_of(d.properties))


def day_of(raw: object) -> date | None:
    try:
        return date.fromisoformat(str(raw or "")[:10])
    except ValueError:
        return None


def due_day(record: dict, made: datetime | None) -> date | None:
    """When a set is next due: its review record's day, else the day after it was made."""
    kept = day_of((record.get("review") or {}).get("due"))
    if kept:
        return kept
    return made.date() + timedelta(days=1) if made else None
