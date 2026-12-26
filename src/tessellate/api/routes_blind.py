"""`/models/blind`: a blind A and B comparison of two installed models (L-chat-822; `ai/blind.py` holds the rules).

The server keeps which model is behind A and B until the vote, so the page cannot show it early. Local only.
"""

from __future__ import annotations

from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from tessellate.ai import blind, presets
from tessellate.api.routes_bench import NOT_RUNNING
from tessellate.api.this_computer import this_computer_only
from tessellate.core import deps

router = APIRouter(prefix="/models/blind", tags=["models"], dependencies=[Depends(this_computer_only)])


class Column(BaseModel):
    model: str = Field(max_length=200)
    note: str = Field(default="", max_length=blind.NOTE_LIMIT)
    mode: str = Field(default=presets.DEFAULT_MODE, max_length=20)


PROMPT_LIMIT = 800


class Cast(BaseModel):
    """A vote put back (Undo of a delete): the record `vote` returned."""

    id: str = Field(max_length=40)
    a_model: str = Field(max_length=200)
    b_model: str = Field(max_length=200)
    choice: str = Field(pattern="^(a|b|tie)$")
    prompt: str = Field(default="", max_length=200)


class Vote(BaseModel):
    choice: str = Field(pattern="^(a|b|tie)$")


def _config():
    return deps.peek_config() or deps.get_config()


@router.get("/prompts")
def prompts() -> dict:
    modes = [{"id": m.id, "label": m.label} for m in presets.MODES.values()]
    return {"groups": blind.groups(), "modes": modes, "mode": presets.DEFAULT_MODE}


@router.get("/tally")
def tally() -> dict:
    votes = _config().get_preference(blind.PREF, []) or []
    return {"models": blind.tally(votes), "votes": len(votes)}


@router.get("/round")
def start(
    prompt: str = Query(min_length=1, max_length=PROMPT_LIMIT),
    a: str = Query(max_length=200),
    b: str = Query(max_length=200),
    note_a: str = Query(default="", max_length=blind.NOTE_LIMIT),
    note_b: str = Query(default="", max_length=blind.NOTE_LIMIT),
    mode_a: str = Query(default=presets.DEFAULT_MODE, max_length=20),
    mode_b: str = Query(default=presets.DEFAULT_MODE, max_length=20),
) -> dict:
    """Both models answer; the reply is the whole result and only the round's token is kept, so this is a read."""
    body = SimpleNamespace(prompt=prompt, a=Column(model=a, note=note_a, mode=mode_a), b=Column(model=b, note=note_b, mode=mode_b))
    provider = deps.get_ollama()
    if not provider.is_running():
        raise HTTPException(status_code=409, detail=NOT_RUNNING)
    from tessellate.api.routes_models import _installed_models, _name_matches

    installed = _installed_models(True)
    for column in (body.a, body.b):
        if not _name_matches(column.model, installed):
            raise HTTPException(status_code=400, detail=f"{column.model} is not installed.")
    answered = []
    for column in (body.a, body.b):
        try:
            text = (provider.chat(column.model, blind.messages(body.prompt, column.note), mode=column.mode).get("content") or "").strip()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=502, detail=f"{column.model} could not answer. Check that the model server is running.") from exc
        answered.append((column.model, text))
    #: The shuffle puts one column under A; the reply text travels with its model.
    first, second = blind.shuffled(*answered)
    return {"round": blind.open_round(body.prompt, first[0], second[0]), "a": first[1], "b": second[1]}


@router.post("/round/{token}/vote")
def vote(token: str, body: Vote) -> dict:
    done = blind.close_round(token, body.choice)
    if done is None:
        raise HTTPException(status_code=404, detail="That round was already voted on or has expired.")
    _keep(done)
    return done


def _keep(record: dict) -> None:
    votes = list(_config().get_preference(blind.PREF, []) or [])
    votes.append(record)
    _config().set_preference(blind.PREF, votes[-blind.MAX_VOTES:])


@router.post("/votes")
def recast(body: Cast) -> dict:
    """Put a vote back (Undo of removing it)."""
    record = body.model_dump()
    if not any(v.get("id") == record["id"] for v in _config().get_preference(blind.PREF, []) or []):
        _keep(record)
    return record


@router.delete("/votes/{vote_id}")
def unvote(vote_id: str) -> dict:
    votes = list(_config().get_preference(blind.PREF, []) or [])
    kept = [v for v in votes if v.get("id") != vote_id]
    _config().set_preference(blind.PREF, kept)
    return {"removed": len(votes) - len(kept)}
