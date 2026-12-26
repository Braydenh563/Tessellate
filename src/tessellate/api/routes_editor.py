"""`POST /editor/read`: the margin reader's one route (WORLD_CLASS_PLAN I2).

The reading is `ai/margin.py`. This is the door and the two rules that belong
at it: the `margin_reader` switch (Settings, What the notebook learned) turns
the whole thing off, and `judge` asks the model only when one is up, so the
editor's second request never waits on a model that is not there.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import facts, margin
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.deps import get_session
from tessellate.repo import documents as documents_repo
from tessellate.repo import notes as notes_repo

router = APIRouter(prefix="/editor", tags=["editor"])


class ReadBody(BaseModel):
    paragraph: str = Field(max_length=margin.MAX_CHARS * 2)
    entry_id: int | None = None
    document_id: int | None = None
    ordinal: int = 0
    #: Sources already shown in this editing session, never shown twice.
    exclude: list[int] = Field(default_factory=list, max_length=200)
    #: Ask the model for the relation (the editor's second request).
    judge: bool = False


def _writing_private(session: Session, body: ReadBody) -> bool:
    """Whether the words sent are a private note's or document's: read against the notebook here, never sent to a model."""
    entry = notes_repo.find(session, body.entry_id) if body.entry_id else None
    document = documents_repo.find(session, body.document_id) if body.document_id else None
    return bool((entry and entry.is_private) or (document and document.is_private))


@router.post("/read")
def read(body: ReadBody, session: Session = Depends(get_session)) -> dict:
    config = deps.get_config()
    if not facts.enabled(config, "margin_reader"):
        return {"cards": [], "judged": False, "off": True}
    provider, model, embeddings = None, "", None
    private = _writing_private(session, body)
    if body.judge and not private:
        try:
            candidate = deps.get_ollama()
            if candidate.is_running():
                provider, model = candidate, deps.get_model_manager().utility_model()
        except Exception:  # noqa: BLE001  # no model is the fast path, not an error
            provider = None
    if not private:
        try:
            embeddings = deps.get_embeddings()
        except Exception:  # noqa: BLE001  # words alone answer
            embeddings = None
    result = margin.read(
        session,
        body.paragraph,
        entry_id=body.entry_id,
        exclude=body.exclude,
        embeddings=embeddings,
        provider=provider,
        model=model,
        now=user_now(config),
    )
    result["ordinal"] = body.ordinal
    return result
