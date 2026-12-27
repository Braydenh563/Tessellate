"""The words a lister may show of a reminder: none of one kept on a private note or document. Every answer, digest and
tool that names a reminder reads its text here, so a new one cannot forget the guard (L-general-639)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, private_step_reminders
from tessellate.core.database_models_more import Document

#: What a reminder linked to a private note is called to a model and in chat:
#: its words may be the note's own (a reminder made from a selection), and a
#: private note's words never leave it (the .ics and calendar-link rule,
#: `routes_reminders._event_details`). The Reminders tab still shows them.
PRIVATE_REMINDER = "A reminder on a private note"


def sayable(texts: list[str]) -> list[str]:
    """The ones that are news: a reminder on a private note is counted and is not named."""
    return [t for t in texts if t != PRIVATE_REMINDER]


def private_note_ids(session: Session, ids: list) -> set[int]:
    """Which of these note ids are private (`PRIVATE_REMINDER`; the day's
    activity reads it too, `ai/activity.py`)."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return set()
    return set(session.scalars(select(Entry.id).where(Entry.id.in_(wanted), Entry.is_private.is_(True))).all())


def nameable(session: Session, rows: list) -> list:
    """The reminders an act may name back: one on a private note is not found by its words."""
    texts = reminder_texts(session, rows)
    return [r for r in rows if texts[r.id] != PRIVATE_REMINDER]


def reminder_texts(session: Session, rows: list) -> dict[int, str]:
    """`{reminder id: the words a lister may show}`: `PRIVATE_REMINDER` for one on a private note, its
    text otherwise. Every tool that lists reminders reads its text here (L-general-639), so a new lister
    cannot forget the guard."""
    private = private_note_ids(session, [r.entry_id for r in rows])
    #: A private document's words are kept as a private note's are. Off the table itself: a session that reads for the
    #: AI is shown no private document, so it cannot say which are.
    papers_of = Document.__table__.c
    on = {r.document_id for r in rows if r.document_id is not None}
    papers = set(session.scalars(select(papers_of.id).where(papers_of.id.in_(on), papers_of.is_private.is_(True)))) if on else set()
    stepped = private_step_reminders(session, [r.id for r in rows])  # a private goal's step
    return {r.id: PRIVATE_REMINDER if r.id in stepped or r.entry_id in private or r.document_id in papers else (r.text or "") for r in rows}
