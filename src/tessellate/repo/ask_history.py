"""The Ask history's rows: the browsable list, its counts and the notes a turn cites (L-world-class-820).

`api/routes_ask_history.py` shapes these into summaries. See
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from tessellate.core import question_seal, undo_bin
from tessellate.core.database import LIKE_ESCAPE, AskTurn, Entry, like_escape


def page(session: Session, pinned_only: bool, term: str, limit: int, offset: int) -> tuple[int, list[AskTurn]]:
    """(the filtered total, one page): pinned first, then newest."""
    query = select(AskTurn)
    if pinned_only:
        query = query.where(AskTurn.pinned == True)  # noqa: E712
    if term:
        like = f"%{like_escape(term)}%"
        query = query.where(
            or_(
                *(and_(~question_seal.sealed(column), column.ilike(like, escape=LIKE_ESCAPE)) for column in (AskTurn.question, AskTurn.answer)),
                AskTurn.id.in_(_sealed_matching(session, term)),
            )
        )
    ordered = query.order_by(AskTurn.pinned.desc(), AskTurn.created_at.desc())
    total = session.scalar(select(func.count()).select_from(ordered.subquery())) or 0
    return total, list(session.scalars(ordered.limit(limit).offset(offset)).all())


def _sealed_matching(session: Session, term: str) -> list[int]:
    """Sealed turns match in Python, decrypted by the column on load (a
    question is sealed whenever a vault exists, L-general-637), the newest
    `SEARCH_CAP`; a locked one reads as its placeholder, which never matches."""
    sealed = or_(question_seal.sealed(AskTurn.question), question_seal.sealed(AskTurn.answer))
    rows = session.execute(
        select(AskTurn.id, AskTurn.question, AskTurn.answer).where(sealed).order_by(AskTurn.id.desc()).limit(question_seal.SEARCH_CAP)
    ).all()
    return [row_id for row_id, question, answer in rows if question_seal.matches(question, term) or question_seal.matches(answer, term)]


def counts(session: Session) -> tuple[int, int]:
    """(every turn, the pinned ones)."""
    total = session.scalar(select(func.count(AskTurn.id))) or 0
    pinned = session.scalar(select(func.count(AskTurn.id)).where(AskTurn.pinned == True)) or 0  # noqa: E712
    return total, pinned


def visible_notes(session: Session, ids: Iterable[int], private: bool = False) -> dict[int, Entry]:
    """The cited notes that are not binned, by id; a private one only for a reader who opened the answer (`private`)."""
    return {
        e.id: e
        for e in session.scalars(select(Entry).where(Entry.id.in_(list(ids))))
        if not e.is_deleted and (private or not e.is_private)
    }


def clearable(session: Session, keep_pinned: bool) -> list[AskTurn]:
    query = select(AskTurn)
    if keep_pinned:
        query = query.where(AskTurn.pinned == False)  # noqa: E712
    return list(session.scalars(query).all())


def delete_turn(session: Session, turn: AskTurn) -> None:
    """Delete one turn; the caller keeps its Undo row and commits."""
    session.delete(turn)


def delete_turns(session: Session, turns: Iterable[AskTurn]) -> None:
    for turn in turns:
        session.delete(turn)


def restore_turn(session: Session, data: dict) -> AskTurn:
    """Put a stashed turn back under its old id while that id is free, else a fresh one."""
    taken = session.get(AskTurn, data["id"]) is not None
    row = undo_bin.row_from(AskTurn, data, keep_id=not taken)
    session.add(row)
    return row
