"""Browsing back through the Ask box (Notes tab): every notes-only question
it has answered, not just the last five as a chip row.

Turns are written by routes_chat.py's `chat_stream` (the only caller of the
Ask box) once a real answer has landed; nothing here writes a turn. This
file is read, search, pin and delete only (a delete or a clear also
marks the audit log, so the Ask again row forgets it).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field

from tessellate.api import chat_items, paging
from sqlalchemy.orm import Session

from tessellate.core import deps, question_seal, undo_bin
from tessellate.core.database import AskTurn
from tessellate.core.deps import get_session
from tessellate.repo import ask_history as ask_history_repo
from tessellate.ai.grounding import composed_support, support as grounding_support
from tessellate.entry import manager, private_answers

router = APIRouter(prefix="/ask-history", tags=["ask-history"])

#: A row's answer, cut to a preview length for the list view, the full text
#: is only fetched when a turn is actually opened (GET /{turn_id}).
PREVIEW_CHARS = 220


def _summary(turn: AskTurn | private_answers.TurnShown, hidden_now: bool) -> dict:
    """`hidden_now` (`question_seal.hiding`): an older plain question reads as a sealed one does, locked."""
    answer = turn.answer or ""
    return {
        "id": turn.id,
        "question": question_seal.TURN_HIDDEN if hidden_now and turn.question else turn.question,
        "answer_preview": answer[:PREVIEW_CHARS] + ("…" if len(answer) > PREVIEW_CHARS else ""),
        "search_mode": turn.search_mode,
        "when_phrase": turn.when_phrase,
        "result_count": len(json.loads(turn.raw_result_ids or "[]")),
        "pinned": bool(turn.pinned),
        "created_at": turn.created_at.isoformat(),
    }


@router.get("")
def list_ask_history(
    response: Response,
    q: str = "",
    pinned_only: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """Newest first, pinned first among ties, same ordering Conversation
    uses for the Chat tab's own saved list, for the same reason: the thread
    you keep coming back to shouldn't sink under a week of one-offs."""
    offset = paging.start(cursor, offset)
    total, rows = ask_history_repo.page(session, pinned_only, q.strip(), limit, offset)
    paging.finish(response, offset, limit, total)
    hidden_now = question_seal.hiding(session) if rows else False
    return {
        "turns": [_summary(private_answers.turn_shown(session, t), hidden_now) for t in rows],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.get("/stats")
def ask_history_stats(session: Session = Depends(get_session)) -> dict:
    """A one-line header for the panel: how much is here to browse."""
    total, pinned = ask_history_repo.counts(session)
    return {"total": total, "pinned": pinned}


@router.get("/{turn_id}")
def get_ask_turn(turn_id: int, session: Session = Depends(get_session)) -> dict:
    """The full turn, with its notes hydrated to their current state.

    A note deleted or made private since this question was asked is dropped
    rather than shown: same rule `_attached_notes` (routes_chat.py) applies
    when a note is attached live, kept here for the same reason: a browsed-
    back turn should not resurrect binned content or leak a note that has
    since been marked private.
    """
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle

    turn = private_answers.turn_shown(session, deps.get_or_404(session, AskTurn, turn_id, "That question is not in your history."))
    ids = json.loads(turn.raw_result_ids or "[]")
    note_ids = [i for i in ids if isinstance(i, int)]
    found = ask_history_repo.visible_notes(session, note_ids, private=turn.opened) if note_ids else {}
    notes = {e.id: out for e, out in zip(found.values(), to_out_bulk(session, list(found.values())), strict=True)}
    #: A document, recording or other item is saved as "kind:source:id" (`chat_items.ref`).
    items = chat_items.rows_from_refs(session, ids, private=turn.opened)
    # Preserve the order the answer originally showed them in.
    rows = [row for row in (notes.get(i) if isinstance(i, int) else items.get(str(i)) for i in ids) if row is not None]
    return {
        **_summary(turn, question_seal.hiding(session)),
        "answer": turn.answer,
        #: It quotes something private: `shut` while that is locked, when the answer above is the line that says so.
        "private": bool(turn.sealed_answer),
        "shut": bool(turn.sealed_answer) and not turn.opened,
        "raw_results": [r.model_dump(mode="json") for r in rows],
        "omitted_results": len(ids) - len(rows),
        # Same badge data the live answer had, older rows saved before this
        # field existed fall back to "no explanation" rather than an error.
        "match_info": json.loads(turn.match_info or "{}"),
        "connected_ids": json.loads(turn.connected_ids or "[]"),
        #: The sentence-level citations, so a reopened turn draws the same
        #: numbered markers and the same "grounded in" strip the live answer
        #: had (INBOX 241).
        "grounding": _live_grounding(session, turn),
        #: The low-support notice's numbers, from the stored answer and the
        #: marks as they were written (not the live-filtered ones above: a note
        #: deleted since does not make the answer any better or worse backed
        #: than it was). Same counter as the live stream, so a reopened turn
        #: shows the notice the live one did.
        "support": _saved_support(turn),
    }


def _saved_support(turn: AskTurn | private_answers.TurnShown) -> dict:
    """The notice's numbers for a stored turn, by the counter the live answer
    used: a composed answer's (`composed_support`, never the model-draft
    warning) when no model wrote it, else the model's (chatfoot L6, W1 A5).
    The chat's saved turns branch the same way (routes_conversations.py)."""
    rows = json.loads(turn.grounding or "[]")
    if turn.composed:
        return composed_support(None, rows)
    return grounding_support(turn.answer or "", rows)


def _live_grounding(session: Session, turn: AskTurn | private_answers.TurnShown) -> list[dict]:
    """The turn's citations, minus any whose note is gone.

    Same rule `get_ask_turn` applies to the results themselves: a note
    deleted or made private since the answer was written is dropped rather
    than shown. A citation is a link, so a marker pointing at a note the
    reader cannot open is worse than no marker at all.

    Checked against the database rather than against `raw_results`, which
    would be the cheaper test and the wrong one: a grounding row can name a
    note the model read through a tool, and `routes_chat.py`'s own comment
    at the point these are built says so ("a touched note is not in
    `raw_results`"). Filtering by the result set would silently delete those
    citations from every agent-written turn.
    """
    rows = json.loads(turn.grounding or "[]")
    wanted = {row.get("note_id") for row in rows if isinstance(row.get("note_id"), int)}
    if not wanted:
        return []
    live = set(ask_history_repo.visible_notes(session, wanted, private=turn.opened))
    return [row for row in rows if row.get("note_id") in live]


@router.put("/{turn_id}/pin")
def pin_ask_turn(turn_id: int, pinned: bool, session: Session = Depends(get_session)) -> dict:
    turn = deps.get_or_404(session, AskTurn, turn_id, "That question is not in your history.")
    turn.pinned = pinned
    session.commit()
    return _summary(private_answers.turn_shown(session, turn), question_seal.hiding(session))


@router.delete("/{turn_id}")
def delete_ask_turn(turn_id: int, session: Session = Depends(get_session)) -> dict:
    turn = deps.get_or_404(session, AskTurn, turn_id, "That question is not in your history.")
    #: And off the Ask again row, as `forget_recent_question` does.
    marker = manager.log_action(session, "forgot", "chat", detail=turn.question)
    session.flush()
    #: Kept for Undo (INBOX 898): the turn and the marker that hid its chip.
    token = undo_bin.stash(
        deps.get_config().data_dir,
        "ask-turns",
        {"turns": [undo_bin.row_dict(turn)], "marker_ids": [marker.id] if marker else []},
    )
    ask_history_repo.delete_turn(session, turn)
    session.commit()
    return {"deleted": True, "undo_token": token}


@router.delete("")
def clear_ask_history(
    keep_pinned: bool = True, session: Session = Depends(get_session)
) -> dict:
    """Wipe the browsable history. Pinned turns survive by default, the
    same asymmetry a "clear all" next to a pin button always needs, or
    pinning something means nothing the next time this button is pressed."""
    rows = ask_history_repo.clearable(session, keep_pinned)
    snapshot = [undo_bin.row_dict(row) for row in rows]
    ask_history_repo.delete_turns(session, rows)
    #: The Ask again row under the box is these questions too, read from the
    #: audit log (routes_chat `_recent_questions`); a marker ends it there.
    marker = manager.log_action(session, "cleared", "chat")
    session.flush()
    token = undo_bin.stash(
        deps.get_config().data_dir,
        "ask-turns",
        {"turns": snapshot, "marker_ids": [marker.id] if marker else []},
    )
    session.commit()
    return {"deleted": len(rows), "undo_token": token}


class RestoreBody(BaseModel):
    token: str = Field(min_length=1, max_length=64)


def restore_ask_markers(session: Session, ids: list[int]) -> None:
    """Write the `remembered` row that lifts each `forgot` or `cleared` marker.

    The audit log is a history, so a marker is never edited out: a later row
    says it no longer counts (`routes_chat._recent_questions` reads these).
    """
    for marker_id in ids:
        manager.log_action(session, "remembered", "chat", detail=str(marker_id))


@router.post("/restore")
def restore_ask_turns(body: RestoreBody, session: Session = Depends(get_session)) -> dict:
    """Put back what `DELETE /ask-history[/{id}]` removed (INBOX 898)."""
    config = deps.get_config()
    payload, _ = undo_bin.take(config.data_dir, "ask-turns", body.token)
    put = 0
    for data in payload["turns"]:
        ask_history_repo.restore_turn(session, data)
        put += 1
    session.flush()
    restore_ask_markers(session, payload.get("marker_ids", []))
    session.commit()
    undo_bin.finish(config.data_dir, body.token)
    return {"restored": put}
