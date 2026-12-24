"""Ask a question, get back BOTH a conversational answer and the raw
matching entries: the two-result design from the original idea doc.

Two flavours:
- POST /chat: one blocking JSON response (simple, used by tests/API)
- POST /chat/stream: NDJSON: metadata + raw results first, then the
  model's thinking and answer as live token deltas (what the UI uses)

Plain `def` so the blocking LLM call runs in FastAPI's threadpool.

**Where the pieces are (audit AR3, gods-1101; L-world-class-634).** This file
is the thin FastAPI layer: each route parses its body and calls
`chat_service` (the blocking turn, the streamed turn and everything they do),
or one of the helper layers below. The side routes (Ask again, starters,
follow-ups, the catalogues, compression, the Confirm card's tool run) are in
`routes_chat_meta` (L624). Tests patch the module that holds the code
(`chat_service`, `chat_said`, ...), not this file. Each layer imports only the
layers before it in this list, never `routes_chat`: `chat_attach` (the
attachments), `chat_request` (the request), `chat_pool` (the note pool),
`chat_recent` (the suggestion rows), `chat_web` (the web), `chat_agent` (the
agent's turn), `chat_said` (the composed answer's lines), `chat_turn` (the
streamed turn), `chat_service` (the chat turn itself; it sits in `api/`
because the helpers it calls do, and `ai/` never imports `api/`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from tessellate.api import chat_cited, chat_command, chat_form, chat_slots, once_routes
from tessellate.core.deps import get_session
from tessellate.api.chat_request import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])
router.include_router(chat_form.router)


@router.post("/command/run")
def run_command(body: chat_command.CommandRunBody, session: Session = Depends(get_session)) -> dict:
    """What an act's card showed, after Confirm or Undo (`chat_command.run`)."""
    return chat_command.run(body, session)


@router.get("/related")
def related_to_sources(ids: list[int] = Query(default=[], max_length=20), session: Session = Depends(get_session)) -> dict:
    """The notes linked to an answer's sources, each with why, for the panel beside the chat (L-general-5701):
    a live answer brings its own; one opened again, or written by a model, asks here."""
    return {"items": chat_cited.linked_to(session, set(ids))}


@router.post("", response_model=ChatResponse)
@once_routes.json_route
def chat(body: ChatRequest, session: Session = Depends(get_session)) -> ChatResponse:
    return chat_slots.blocking_turn(body, session)


@router.post("/stream")
@once_routes.stream_route
def chat_stream(body: ChatRequest, session: Session = Depends(get_session)):
    """NDJSON stream. Line types, in order:
    {"type":"status", "stage": "searching"}   (sent immediately, so the
        browser gets a first byte at once instead of waiting on the, often
        cold-start: semantic search; this is what keeps the UI's typing
        indicator alive instead of appearing frozen)
    {"type":"meta", raw_results, search_mode, answered_by}
    {"type":"thinking", "delta": "..."}   (zero or more)
    {"type":"answer", "delta": "..."}     (one or more)
    {"type":"done"}
    """
    # X-Accel-Buffering: no tells reverse proxies (nginx) not to buffer the
    # stream, so tokens reach the browser as they're produced.
    return chat_slots.stream_response(body, session)
