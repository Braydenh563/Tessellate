"""Saved quizzes and decks follow their notes into private (L-chat-3668): a set holds the note's words in another
shape, so it is shut away as a document of its own when one of its notes is made private, and opened again when
none of them is. Every way out of a document already honours a private one, so none needs a rule of its own."""

from __future__ import annotations

import json
import re
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import crypto, vault
from tessellate.core.database import Document, impersonate_workspace
from tessellate.repo import study as repo


#: The run a chat turn belongs to: a question's or a card's head line, or the score line at the end of a quiz
#: (`ai/composer_decks.py`, `ai/composer_study.py`).
_RUN = re.compile(r"\*\*(?:Quiz on|Flashcards from) (.+?)\*\* ·|Quiz finished on \[?\*\*(.+?)\*\*")


def runs_in(text: str) -> set[str]:
    return {(quiz or finished).casefold() for quiz, finished in _RUN.findall(text)}


def questions_of(text: str) -> list[str]:
    """Every question a quiz or a deck can put from this note."""
    from tessellate.ai import study

    return [card.q for card in study.cards(text, facts=True)]


def _not_loaded(session: Session, document: Document, private: bool) -> None:
    raise RuntimeError("entry/private_space.py has not been imported, so a saved set cannot follow its note")


#: Makes a document private or ordinary. `entry/private_space.py` sets it on import (an import back would be a cycle).
switch: Callable[[Session, Document, bool], None] = _not_loaded


def shut(session: Session, entry_id: int, text: str | None) -> None:
    """Seal each set made from this note, in whichever space it is kept; `text` (its words, still readable) finds a
    set saved with no note ids. The record says the note did it, so a set the person made private stays theirs."""
    with impersonate_workspace(session, ""):
        for document in list(repo.marked_rows(session, live_only=False)):
            record = repo.record_of(document.properties)
            if record and not document.is_private and repo.came_from(record, document.content, entry_id, text):
                _seal(session, document, record)


def _seal(session: Session, document: Document, record: dict) -> None:
    document.properties = json.dumps({**json.loads(document.properties), "study": {**record, "shut": True}})
    switch(session, document, True)


def shut_if_private(session: Session, document: Document) -> None:
    """Seal a set just saved from a note that is private already (a quiz open while its note was shut away)."""
    record = repo.record_of(document.properties)
    if record and not document.is_private and repo.any_private(session, record.get("notes") or []):
        _seal(session, document, record)


def reopen(session: Session, entry_id: int, text: str, key: bytes) -> None:
    """Open the sets this note shut, once every one of their notes can be read."""
    with impersonate_workspace(session, ""):
        sealed = select(Document).where(Document.is_private.is_(True), Document.sealed_by_space.is_(False))
        for document in session.scalars(sealed).all():
            try:
                properties = json.loads(crypto.decrypt(key, document.properties))
                content = crypto.decrypt(key, document.content)
            except (crypto.DecryptionError, json.JSONDecodeError, TypeError):
                continue
            record = repo.record_of(json.dumps(properties))
            if not record or not record.pop("shut", False) or not repo.came_from(record, content, entry_id, text):
                continue
            if repo.all_open(session, record.get("notes") or []):
                switch(session, document, False)
                document.properties = json.dumps({**properties, "study": record})


def seal_legacy(session: Session) -> int:
    """Seal the sets an older version left readable though their note was private: they kept no note ids, so each is
    looked for by its cards' words in the private notes. How many. The caller holds the key."""
    key = vault.key()
    open_sets = [(d, record) for d in repo.marked_rows(session, live_only=False) if not d.is_private and (record := repo.record_of(d.properties))]
    if key is None or not open_sets:
        return 0
    sealed = 0
    for entry_id, content in repo.private_texts(session):
        try:
            text = crypto.decrypt(key, content) if crypto.is_encrypted(content) else content
        except crypto.DecryptionError:
            continue
        for document, record in open_sets:
            if not document.is_private and repo.came_from(record, document.content, entry_id, text):
                _seal(session, document, record)
                sealed += 1
    return sealed
