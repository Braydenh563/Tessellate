"""Whose private words are in a writing-desk draft: for one an earlier build stored without saying, and for the space
it belongs to when it is sealed. Every space is looked in, shut private ones too. The answer only ever makes a draft
private, and sealing loses nothing, so a fair doubt is answered yes."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, impersonate_workspace
from tessellate.entry import private_space
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_text import readable_content

#: A line shorter than this says nothing about where it came from.
_LINE = 8
#: A line this long is enough on its own.
_ALONE = 30


def _parts(raw: str) -> tuple[str, set[int]]:
    """The draft's words (earlier versions too) and the note ids it names."""
    try:
        desk = json.loads(raw)
    except ValueError:
        desk = {}
    desk = desk if isinstance(desk, dict) else {}
    rows = [one for key in ("versions", "sources") for one in desk.get(key) or [] if isinstance(one, dict)]
    words = [desk.get("thoughts"), desk.get("draft"), *(one.get("text") for one in rows)]
    ids = [desk.get("noteId"), desk.get("fromNote"), *(one.get("id") for one in rows)]
    return "\n".join(w for w in words if isinstance(w, str)), {i for i in ids if isinstance(i, int)}


def _holds(content: str, text: str, lines: set[str]) -> bool:
    """Whether `text` holds this note's words. One shared heading is not them: it takes a long line, two of the
    note's lines, or every line it has."""
    all_lines = {part.strip() for part in content.splitlines() if len(part.strip()) >= _LINE}
    own = {line for line in all_lines if not line.startswith("#")} or all_lines
    hits = {line for line in own if line in lines or (len(line) >= _ALONE and line in text)}
    return bool(hits) and (len(hits) >= 2 or hits == own or any(len(line) >= _ALONE for line in hits))


def source_of(session: Session, raw: str) -> dict | None:
    """`{"id", "space"}` for the private note whose words the desk holds, or None. A note in a shut private space
    is not named: `id` is None."""
    text, ids = _parts(raw)
    lines = {line.strip() for line in text.splitlines()}
    shut = set(session.info.pop("sealed_workspaces", None) or ())
    try:
        with impersonate_workspace(session, ""), including_binned(session):
            notes = list(session.scalars(select(Entry).where(Entry.is_private.is_(True))))
            found = next((n for n in notes if n.id in ids), None)
            found = found or next((n for n in notes if _holds(readable_content(n), text, lines)), None)
            if found is None:
                return None
            space = private_space.is_private_space(session, found.workspace_id)
            return {"id": None if found.workspace_id in shut else found.id, "space": space}
    finally:
        if shut:
            session.info["sealed_workspaces"] = list(shut)
