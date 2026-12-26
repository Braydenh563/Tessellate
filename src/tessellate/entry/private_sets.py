"""Saved quizzes and decks follow their notes into private (L-chat-3668): a set holds the note's words in another
shape, so it is shut away as a document of its own when one of its notes is made private, and opened again when
none of them is. Every way out of a document already honours a private one, so none needs a rule of its own."""

from __future__ import annotations

import json
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import crypto
from tessellate.core.database import Document
from tessellate.repo import study as repo


def _not_loaded(session: Session, document: Document, private: bool) -> None:
    raise RuntimeError("entry/private_space.py has not been imported, so a saved set cannot follow its note")


#: Makes a document private or ordinary. `entry/private_space.py` sets it on import (an import back would be a cycle).
switch: Callable[[Session, Document, bool], None] = _not_loaded


def shut(session: Session, entry_id: int, text: str | None) -> None:
    """Seal each set made from this note; `text` (its words, still readable) finds a set saved with no note ids."""
    for document in list(repo.marked_rows(session, live_only=False)):
        record = repo.record_of(document.properties)
        if record and not document.is_private and repo.came_from(record, document.content, entry_id, text):
            switch(session, document, True)


def reopen(session: Session, entry_id: int, text: str, key: bytes) -> None:
    """Open the sets this note shut, once every one of their notes can be read."""
    for document in session.scalars(select(Document).where(Document.is_private.is_(True), Document.sealed_by_space.is_(False))).all():
        try:
            record = repo.record_of(crypto.decrypt(key, document.properties))
            content = crypto.decrypt(key, document.content)
        except (crypto.DecryptionError, json.JSONDecodeError, TypeError):
            continue
        if record and repo.came_from(record, content, entry_id, text) and repo.all_open(session, record.get("notes") or []):
            switch(session, document, False)
