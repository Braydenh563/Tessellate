"""Which reminders the chat may count or say (`spoken`)."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.core import events, vault
from tessellate.core.database import Entry, Space, private_step_reminders
from tessellate.core.database_models_more import Document

def own_space(session: Session) -> str:
    """The private space the question is asked inside, while the vault is open, else "" (the rule of `core/ai_reads`,
    by the space the request names, so the Statistics page keeps it too)."""
    asked = session.info.get("workspace_id") or ""
    if not asked or vault.key() is None:
        return ""
    return asked if session.scalar(select(Space.id).where(Space.id == asked, Space.is_private.is_(True))) else ""


def private_note_ids(session: Session, ids: list) -> set[int]:
    """Which of these note ids are private (the day's activity reads it too, `ai/activity.py`). Off the table itself,
    as for documents below: a session that reads for the AI is shown no private row, so it cannot say which are."""
    notes, wanted = Entry.__table__.c, {i for i in ids if i is not None}
    if not wanted:
        return set()
    return set(session.scalars(select(notes.id).where(notes.id.in_(wanted), notes.is_private.is_(True))))


def spoken(session: Session, rows) -> list:  # noqa: ANN001
    """The one rule for reminders, wherever the chat speaks (L-chat-7400, L-general-639): one in a private space, on a
    private note or document, or a private goal's step is neither counted nor said, but inside its own open private
    space, where its words are read. An outside agent is inside none. Every answer, digest and tool that counts or
    names a reminder asks here, so a new one cannot forget the guard."""
    rows = list(rows)
    if not rows:
        return rows
    own = "" if events.current_actor().startswith(events.ACTOR_AGENT_PREFIX) else own_space(session)
    spaces, papers = Space.__table__.c, Document.__table__.c
    shut = set(session.scalars(select(spaces.id).where(spaces.is_private.is_(True))))
    #: What it hangs on is private by its own flag or by its space, off the tables (as `private_note_ids`).
    held = {}
    for key, table in (("entry_id", Entry.__table__.c), ("document_id", papers)):
        on = {getattr(r, key) for r in rows} - {None}
        held[key] = set(session.scalars(select(table.id).where(table.id.in_(on), or_(table.is_private.is_(True), table.workspace_id.in_(shut))))) if on else set()
    stepped = private_step_reminders(session, [r.id for r in rows])
    return [r for r in rows if (own and r.workspace_id == own)
            or not (r.workspace_id in shut or r.entry_id in held["entry_id"] or r.document_id in held["document_id"] or r.id in stepped)]
