"""What Chat says about private notes: that it never reads them, and where they are.

"What does my private note say?" was searched for like any words: with no model "I found no mention of
private", and with one ten unrelated notes went to it and a made-up line stood (audit 1222 B1). A private
note attached by hand was dropped without a word, and the answer came from other notes (A1). The app says
both itself, model or none, before anything is searched.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import composer_digest_sentences
from tessellate.core import ai_reads
from tessellate.core.database import Attachment, Document, Entry
from tessellate.core.lazyre import lazy_compile
from tessellate.entry import manager

_NOUN = r"(?:private|locked) (?:notes?|entry|entries)"
_READ = (
    r"(?:read|say|says|said|see|open up|look (?:at|in|into|through)|search|summari[sz]e|sum up|quote|show|tell|list|know|find|"
    r"use|check|contains?|hold|holds|mention|mentions|written|in|inside|about|access)"
)
#: A wish to read one, never a count ("how many"), a how-to ("how do I make a note private") or the making of one.
_ASKS = lazy_compile(rf"\b{_READ}\b[^.?!]{{0,40}}\b{_NOUN}\b|\b{_NOUN}\b[^.?!]{{0,30}}\b{_READ}\b", re.I)
_NOT = lazy_compile(
    r"\bhow (?:many|do|can|should|to)\b|\bnumber of\b|\bcount\b|\b(?:encrypted|encryption|password|stored)\b|"
    r"\b(?:make|making|made|turn|mark|create|add|write|start|new|unlock|lock|delete|bin|move|tag|rename|remind)\b|\bwhat (?:is|are) (?:a )?private notes?\s*\??$",
    re.I,
)

NEVER = "I never read private notes."
STEP = "Opened nothing: what is private stays out of chat, and nothing was searched."
_STAYS = "Private {things} stay out of chat, so I have not read {it}."


def asked(question: str) -> bool:
    """Whether the question wants what a private note says."""
    text = " ".join((question or "").split())
    return bool(_ASKS.search(text)) and not _NOT.search(text)


def _where(ids: list[int]) -> str:
    if len(ids) == 1:
        return f"You have 1: [open it](#/notes/{ids[0]})."
    return f"You have {len(ids)}. They are in Notes, under Private."


def answer(session: Session, question: str) -> str:
    """The reply to a question about what private notes hold, or ""."""
    if not asked(question) or ai_reads.own_space(session):
        return ""
    ids = list(session.scalars(manager.note_filter(select(Entry.id)).where(Entry.is_private.is_(True)).order_by(Entry.id.desc())))
    return f"{NEVER} {_where(ids)}" if ids else "You have no private notes. When you make one, I never read it."


def left_out(session: Session, note_ids: list[int], document_ids: list[int], file_ids: list[int]) -> list[str]:
    """What of the attached is private, a noun each ("note", "document", "file"); a board is a note's row."""
    out: list[str] = []
    if note_ids:
        rows = session.scalars(select(Entry).where(Entry.id.in_(note_ids), Entry.is_private.is_(True), Entry.is_deleted.is_(False)))
        out += ["board" if row.is_board else "note" for row in rows if ai_reads.kept_out(session, row)]
    if document_ids:
        with ai_reads.reading_for_ai(session, on=False):
            rows = session.scalars(select(Document).where(Document.id.in_(document_ids), Document.is_private.is_(True)))
            out += ["document" for row in rows if ai_reads.kept_out(session, row)]
    if file_ids:
        #: A file on a private note is part of it (`chat_attach._on_a_private_note`).
        rows = session.scalars(select(Entry).join(Attachment, Entry.id == Attachment.entry_id).where(Attachment.id.in_(file_ids), Entry.is_private.is_(True)))
        out += ["file" for row in rows if ai_reads.kept_out(session, row)]
    return out


def said(kinds: list[str]) -> str:
    """The reply when everything attached was private, or the line on the trail when some was."""
    if not kinds:
        return ""
    noun = kinds[0] if len(set(kinds)) == 1 else "thing"
    if len(kinds) == 1:
        return f"That {noun} is private. {_STAYS.format(things=noun + 's', it='it')}"
    return f"Those {noun}s are private. {_STAYS.format(things=noun + 's', it='them')}"


def reply(session: Session, question: str, body) -> str:  # noqa: ANN001 - api.chat_request.ChatRequest
    """The whole answer where private notes are what was asked about or all that was handed over, else "".

    What was handed over is what is attached, or for "Summarise this" what is open."""
    note_ids, document_ids, file_ids = [*body.note_ids, *body.board_ids], list(body.document_ids), list(body.file_ids)
    if not (note_ids or document_ids or file_ids or body.media_file_ids) and composer_digest_sentences.about_this(question):
        note_ids = [i for i in (body.open_note_id, body.open_board_id) if i]
        document_ids = [body.open_document_id] if body.open_document_id else []
    kinds = left_out(session, note_ids, document_ids, file_ids)
    if kinds and len(kinds) == len({*note_ids}) + len({*document_ids}) + len({*file_ids}) and not body.media_file_ids:
        return said(kinds)
    return answer(session, question)


def events(session: Session, question: str, body) -> list[dict]:  # noqa: ANN001
    """The reply as a turn's events, or []. Said word for word with a model up too: one asked about a note it
    was never handed makes one up. `read_by` is the trail's step, in place of "searched your notes"."""
    text = reply(session, question, body)
    return [{"type": "answer", "delta": text, "records": True, "read_by": STEP}] if text else []
