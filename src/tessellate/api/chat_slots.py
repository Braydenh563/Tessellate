"""The chat routes' model-turn slots (L-general-676): one of `concurrency.MODEL_TURNS` is held from the
moment a turn is accepted until it ends, so past the cap a turn is a 429 in plain words, before any
line goes out, and unrelated reads keep their worker threads."""

from __future__ import annotations

from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from tessellate.api import chat_service
from tessellate.api.chat_request import ChatRequest, ChatResponse
from tessellate.core import ai_reads, concurrency


def _reads_for(body: ChatRequest, session: Session) -> None:
    """What this turn may read: the words of it and of the two questions before, and the notes handed over."""
    ai_reads.answer_for_ai(session)
    asked = " ".join([body.question, *(turn.question for turn in body.history[-2:])])
    ai_reads.as_notes_show(session, asked, body.note_ids)


def stream_response(body: ChatRequest, session: Session) -> StreamingResponse:
    """`chat_service.stream_lines` as the NDJSON response; the slot goes back when the stream ends or is closed."""
    _reads_for(body, session)
    slot = concurrency.take_turn()
    try:
        lines = concurrency.holding(slot, chat_service.stream_lines(body, session))
    except BaseException:
        slot.release()
        raise
    # The background task covers a stream that is never started (a client gone before the first line).
    return StreamingResponse(
        lines, media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
        background=BackgroundTask(slot.release),
    )


def blocking_turn(body: ChatRequest, session: Session) -> ChatResponse:
    """`chat_service.blocking_turn`, holding a slot while it runs."""
    _reads_for(body, session)
    slot = concurrency.take_turn()
    try:
        return chat_service.blocking_turn(body, session)
    finally:
        slot.release()
