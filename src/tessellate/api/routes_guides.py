"""Writing guides, read side (L-chat-842): the list and the composer's offer.

Saving and deleting a guide is a write of the `writing_guides` preference
(PUT /preferences), so Settings' history undoes it like any other setting;
nothing here writes.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from tessellate.ai import writing_guides
from tessellate.core import deps

router = APIRouter()


@router.get("/guides")
def list_guides() -> dict:
    """Every guide the chat and the document AI panel can attach, built-ins first."""
    return {
        "guides": writing_guides.catalog(deps.get_config()),
        #: A saved guide of one of these names replaces the built-in, so Settings offers Reset for it.
        "builtin_names": [g["name"] for g in writing_guides.BUILTIN_GUIDES],
        "max_attached": writing_guides.MAX_ATTACHED,
    }


@router.get("/guides/offer")
def offer_guides(
    text: str = Query(default="", max_length=2000),
    attached: list[str] = Query(default_factory=list, max_length=writing_guides.MAX_ATTACHED),
) -> dict:
    """The guides worth offering for what is being typed; never attaches one."""
    return {"offer": writing_guides.offer(text, deps.get_config(), attached)}
