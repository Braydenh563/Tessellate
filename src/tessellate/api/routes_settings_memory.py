"""The memory stream: the standing instructions the AI saved, listed, switched off, answered and forgotten.

Moved out of `routes_settings.py` whole (L-world-class-914, a pure move); mounted in app.py beside that module's router.
"""


from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, Query, Response

from tessellate.api import paging
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import adapt_writing, chat_directives, memory
from tessellate.core import deps
from tessellate.core.deps import get_session
from tessellate.repo import preferences as preferences_repo

router = APIRouter(tags=["settings"])



# --- the memory stream (ROADMAP §39B) ---------------------------------------------
#
# What the AI has been told to remember, and the ability to un-tell it.
#
# `save_user_preference` lets the model write standing instructions that it
# then receives in its own system prompt on every later turn. That is a useful
# feature and a slightly alarming one, because it shipped with no way to see
# the list: the assistant's behaviour could change permanently, for a reason
# the user could not inspect, edit or undo. A rule you cannot read is
# indistinguishable from the model simply behaving oddly.
#
# So: list them, switch one off, delete one. `active` is a toggle rather than
# only a delete because "stop doing this for now" and "you never should have
# saved that" are different intentions, and the agent already filters on it.


class PreferenceBody(BaseModel):
    content: str | None = Field(default=None, max_length=memory.MAX_PREFERENCE_CHARS)
    active: bool | None = None
    #: Undo of answering a proposal (INBOX 898) puts the question back; Redo
    #: answers it again by sending `proposed: false` with the verdict.
    proposed: bool | None = None
    #: Core, recall or archive (L-chat-845); moving a fact between them is how it is promoted or demoted.
    tier: str | None = Field(default=None, pattern="^(core|recall|archive)$")


class ProposalAnswer(BaseModel):
    """Yes or no to a preference the model suggested."""

    accept: bool


def source_label(source: str | None) -> str:
    """Who suggested a preference, in words (L-chat-355): never "Atlas" for an outside program or after outside text."""
    source = source or ""
    if source.startswith("mcp:"):
        return f"Suggested by an outside program: {source[4:] or 'unnamed'}"
    if source == "outside":
        return "Suggested after Atlas read outside text"
    return "Suggested by Atlas"


def provenance(source: str | None, proposed: bool) -> str:
    """Where a memory line came from, said on every row, not only a pending one (L-chat-847, A3).

    `you` is a line typed in Settings, `atlas` a suggestion from the app's own
    turns, `outside` and `mcp:<name>` as `source_label`. A row from before the
    source was recorded (empty) claims nothing."""
    source = source or ""
    if proposed:
        return source_label(source) if source else "Suggested by Atlas"
    if source == "you":
        return "Added by you"
    if not source:
        return "Saved before sources were kept"
    return f"{source_label(source)}; you accepted it"


def _preference_out(row) -> dict:  # noqa: ANN001  # a UserPreference
    return {
        "id": row.id,
        "content": row.content,
        "active": bool(row.active),
        # Waiting for an answer, the model wrote it, the user has not said
        # yes. A third state, not "off": it is out of the prompt *and* the UI
        # shows it as a question rather than as a switch someone flipped.
        "proposed": bool(getattr(row, "proposed", False)),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "tier": getattr(row, "tier", "core") or "core",
        "source": getattr(row, "source", "") or "",
        "source_label": source_label(getattr(row, "source", "")),
        "provenance": provenance(getattr(row, "source", ""), bool(getattr(row, "proposed", False))),
        # What the row's menu needs to edit it or turn it up or down (`/adapt/style|memory/{id}`).
        "styled": bool(chat_directives.targets(row.content or "")),
        **adapt_writing.ways(row.content or ""),
    }


#: One page of the memory stream. Bounded because only the *active*
#: preferences are capped (`MAX_ACTIVE_PREFERENCES`): the switched-off ones
#: and the model's unanswered proposals accumulate for the life of the
#: notebook, and they are in this list too.
#:
#: The default is the maximum here for the reason `GALLERY_PAGE_SIZE` records
#: at length: the one caller (`app.js` 27411) reads the whole object and
#: cannot page it, because the response is `{preferences, ...}` rather than an
#: array. A thousand standing instructions is far past any real notebook and
#: is a bound the app fixes, which is what this class of flaw is about.
MEMORY_PAGE_SIZE = 1000
MEMORY_PAGE_SIZE_MAX = 1000


def _memory_block_chars(session: Session) -> int:
    """Characters the memory block adds, not the default persona it sits on (L-chat-359)."""
    base = "\u0000"
    return max(0, len(memory.persona_with_memory(session, base).strip()) - len(base))


@router.get("/memory")
def list_memory(
    response: Response,
    limit: int = Query(default=MEMORY_PAGE_SIZE, ge=1, le=MEMORY_PAGE_SIZE_MAX),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """A page of what the AI has been told to remember, newest first."""
    offset = paging.start(cursor, offset)
    total, rows = preferences_repo.page(session, limit, offset)
    paging.finish(response, offset, limit, total)
    sent = {r.id for r in memory.core_in_prompt(session)}
    return {
        #: `sent`: this row is in the prompt now. An always-sent row the budget had no room for is not.
        "preferences": [{**_preference_out(r), "sent": r.id in sent} for r in rows],
        "total": total,
        # The UI says which of these actually reach the model. Only the active
        # ones do, and only until the character budget runs out, newest first,
        # so a long-standing list quietly stops including its oldest entries.
        # Showing the budget beats letting someone wonder why rule 41 is ignored.
        "budget_chars": memory.MEMORY_STREAM_BUDGET_CHARS,
        "in_prompt": _memory_block_chars(session),
    }


@router.post("/memory", status_code=201)
def add_memory(body: PreferenceBody, session: Session = Depends(get_session)) -> dict:
    """Write a standing instruction by hand.

    `save_user_preference` lets the *model* add one when you tell it something
    in conversation. This is the other direction, and it is the one people
    reach for first: "I want it to always do X" is a thing you know before you
    have had the conversation that would teach it.

    Same limits as the tool, deliberately, the cap exists because every active
    preference is replayed into the system prompt on every round, and that is
    true whoever typed it.
    """
    from tessellate.ai.tools import MAX_ACTIVE_PREFERENCES

    text_ = (body.content or "").strip()
    if not text_:
        raise HTTPException(status_code=422, detail="A preference can't be empty.")

    active = preferences_repo.active(session)
    if any(preferences_repo.said_alike(row.content) == preferences_repo.said_alike(text_) for row in active):
        raise HTTPException(status_code=409, detail="That one is already saved.")
    if sum(1 for row in active if row.tier != "archive") >= MAX_ACTIVE_PREFERENCES:  # an archived fact is kept, not carried (L-chat-845)
        raise HTTPException(
            status_code=409,
            detail=(
                f"There are already {len(active)} saved preferences, which is the "
                "limit. Turn one off before adding another."
            ),
        )

    row = preferences_repo.add(session, text_)
    row.source = "you"
    session.commit()
    session.refresh(row)
    return _preference_out(row)


@router.post("/memory/{preference_id}/answer")
def answer_memory_proposal(
    preference_id: int, body: ProposalAnswer, session: Session = Depends(get_session)
) -> dict:
    """Accept or decline a preference the model suggested.

    Asked for directly: "can the ai pick up things and suggest the user adds it
    as a preference in that section with an accept or deny or similar popup??"
    - and the shape of the old behaviour is why that is the right question.
    `save_user_preference` used to write a standing instruction into every
    future system prompt with no confirmation at all, so a model that misread
    one sentence gave itself a permanent rule its user never agreed to.

    **Declining does not delete the row**, and that is deliberate: the
    duplicate check in `_save_user_preference` looks at *every* preference, so
    a kept row is what stops the model proposing the same thing again an hour
    later. It reads as an ordinary switched-off preference afterwards, which
    it is: and can be switched on if the user changes their mind.

    Answering something that is not a proposal is a no-op rather than an
    error: two windows, two clicks, one of them second.
    """
    from tessellate.core.database import UserPreference

    row = deps.get_or_404(session, UserPreference, preference_id, "That preference could not be found.")
    if not getattr(row, "proposed", False):
        return _preference_out(row)
    row.proposed = False
    row.active = bool(body.accept)
    session.commit()
    session.refresh(row)
    return _preference_out(row)


@router.patch("/memory/{preference_id}")
def update_memory(
    preference_id: int, body: PreferenceBody, session: Session = Depends(get_session)
) -> dict:
    from tessellate.core.database import UserPreference

    row = deps.get_or_404(session, UserPreference, preference_id, "That preference could not be found.")
    if body.content is not None:
        text_ = body.content.strip()
        if not text_:
            raise HTTPException(status_code=422, detail="A preference can't be empty.")
        row.content = text_
    if body.active is not None:
        row.active = body.active
    if body.proposed is not None and hasattr(row, "proposed"):
        row.proposed = body.proposed
    if body.tier is not None:
        row.tier = body.tier
    session.commit()
    session.refresh(row)
    return _preference_out(row)


@router.delete("/memory/{preference_id}")
def forget_memory(preference_id: int, session: Session = Depends(get_session)) -> dict:
    from tessellate.core.database import UserPreference

    row = deps.get_or_404(session, UserPreference, preference_id, "That preference could not be found.")
    preferences_repo.delete(session, row)
    session.commit()
    return {"status": "ok"}
