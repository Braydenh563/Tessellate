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

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import acts, consent_store, frame_refs
from tessellate.api import chat_form, chat_slots, once_routes
from tessellate.core.deps import get_session
from tessellate.api.chat_request import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])
router.include_router(chat_form.router)


class CommandRunBody(BaseModel):
    """A confirmed act's steps, or an act's undo steps (decision 38). `consent_id`
    is the card's own id: the steps parked under it run, in the card's words. `only`:
    the places still ticked on a card of separate suggestions, None for all of them."""

    consent_id: str | None = Field(default=None, max_length=40)
    only: list[int] | None = Field(default=None, max_length=60)
    steps: list[dict] = Field(default_factory=list, max_length=60)
    skipped: list[dict] = Field(default_factory=list, max_length=60)


@router.post("/command/run")
def run_command(body: CommandRunBody, session: Session = Depends(get_session)) -> dict:
    """Run what an act's card showed, after Confirm, or take it back (Undo).
    Only the steps `commands.RUNNABLE` names run, each through the agent's own tool door."""
    from tessellate.ai import commands

    if not body.steps:
        raise HTTPException(status_code=400, detail="There is nothing to run.")
    if any(str(step.get("name") or "") not in commands.RUNNABLE for step in body.steps):
        raise HTTPException(status_code=404, detail="That names a step this app does not run from Chat.")
    if consent_store.was_spent(body.consent_id):
        raise HTTPException(status_code=409, detail="That card was already answered.")
    held = consent_store.peek(body.consent_id)
    if body.consent_id and not held:  # expired: the page's steps are not trusted once the parked card is gone
        raise HTTPException(status_code=409, detail="This offer has expired. Ask again to redo it.")
    if body.only is not None and not acts.picked((held or {}).get("steps") or [], body.only):
        raise HTTPException(status_code=400, detail="Tick at least one to run.")
    done = acts.run_confirmed(session, body.steps, body.skipped, body.consent_id, body.only)
    return {"ok": done["ok"], "summary": done["summary"], "undo": done["undo"], "open": done.get("open"), "made": frame_refs.made(body.steps, done["undo"]) if done["ok"] else {}}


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
