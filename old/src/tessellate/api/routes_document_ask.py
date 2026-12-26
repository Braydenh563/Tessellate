"""`/documents/{id}/ai-ask`: the AI panel's Ask mode and its per-document thread (L-documents-300).

Access is `/ai-edit`'s: the document is read through `document_repo.get`, so a
document in another space, a binned one or one in a locked private space is a
404. Answers come from `ai/document_ask.py`; the text is never touched.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from tessellate.ai import document_ask
from tessellate.core import deps
from tessellate.core.deps import get_session
from tessellate.repo import documents as document_repo

router = APIRouter(prefix="/documents", tags=["documents"])

#: A thread older than this many exchanges is dropped, newest kept.
MAX_TURNS_PER_DOCUMENT = 50


class AskPair(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=20_000)


class AskBody(BaseModel):
    question: str = Field(max_length=2000)

    @field_validator("question")
    @classmethod
    def _not_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Type a question first.")
        return value


class ThreadBody(BaseModel):
    """The thread as it should read, sent back by Undo and Redo."""

    turns: list[AskPair] = Field(max_length=MAX_TURNS_PER_DOCUMENT)


def _turn(row) -> dict:  # noqa: ANN001
    return {"id": row.id, "question": row.question, "answer": row.answer, "created_at": row.created_at.isoformat()}


@router.get("/{document_id}/ai-ask")
def ask_thread(document_id: int, session: Session = Depends(get_session)) -> dict:
    document_repo.get(session, document_id)
    return {"turns": [_turn(row) for row in document_repo.ask_turns(session, document_id)]}


@router.post("/{document_id}/ai-ask")
def ask(document_id: int, body: AskBody, session: Session = Depends(get_session)) -> dict:
    document = document_repo.get(session, document_id)
    earlier = [(row.question, row.answer) for row in document_repo.ask_turns(session, document_id)]
    text = document_ask.answer(
        document.content or "", body.question, earlier, deps.get_model_manager().for_feature("documents"), deps.get_ollama()
    )
    if text is None:
        #: Nothing is stored for a question nobody answered: the thread is what was said.
        return {"turn": None, "message": document_ask.offline_message(), "ollama_running": False}
    row = document_repo.add_ask_turn(session, document_id, body.question, text, MAX_TURNS_PER_DOCUMENT)
    session.commit()
    session.refresh(row)
    return {"turn": _turn(row), "message": "", "ollama_running": True}


@router.delete("/{document_id}/ai-ask")
def clear_thread(document_id: int, session: Session = Depends(get_session)) -> dict:
    document_repo.get(session, document_id)
    document_repo.clear_ask_turns(session, document_id)
    session.commit()
    return {"turns": []}


@router.put("/{document_id}/ai-ask")
def set_thread(document_id: int, body: ThreadBody, session: Session = Depends(get_session)) -> dict:
    """Undo and Redo of an ask or a Clear put the thread back as the panel last showed it."""
    document_repo.get(session, document_id)
    document_repo.replace_ask_turns(session, document_id, [(t.question, t.answer) for t in body.turns])
    session.commit()
    return {"turns": [_turn(row) for row in document_repo.ask_turns(session, document_id)]}
