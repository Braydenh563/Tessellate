"""Seeding the sample notes, shared by the Guide's route and the chat act (no import of routes_help, so no lazy cycle)."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.api import routes_entries
from tessellate.entry.schemas import EntryCreate
from tessellate.core import deps
from tessellate.entry import sample_notebook

#: Offered once per notebook, not per browser: kept with the notebook's own
#: preferences, so a second window or device does not offer it again.
SAMPLE_ADDED_KEY = "sample_notebook_added"
#: The categories the sample made, so Remove takes those away too.
SAMPLE_CATEGORIES_KEY = "sample_notebook_categories"


def add_samples(session: Session) -> dict:
    """The sample notes, each saved the way a typed note is (`routes_entries.create_entry`: its dates, its [[links]], its
    search index), with its category named so nothing waits on a model."""
    if sample_notebook.live_samples(session):
        raise HTTPException(status_code=409, detail="The sample notes are already in this notebook.")
    before = sample_notebook.category_ids(session)
    ids = []
    for note in sample_notebook.SAMPLE_NOTES:
        body = EntryCreate(content=note["content"], category=note["category"], tags=[*note["tags"], sample_notebook.SAMPLE_TAG])
        ids.append(routes_entries.create_entry(body=body, session=session).id)
    config = deps.get_config()
    config.set_preference(SAMPLE_ADDED_KEY, True)
    config.set_preference(SAMPLE_CATEGORIES_KEY, sorted(sample_notebook.category_ids(session) - before))
    return {"created": len(ids), "ids": ids}


def config_categories() -> list[int]:
    """The categories the last sample added made (kept for its Remove and the chat act's Undo)."""
    return list(deps.get_config().get_preference(SAMPLE_CATEGORIES_KEY, []) or [])
