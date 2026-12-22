"""Matching records for an answer that names notes in its words (L-chat-962): the notes a composed
answer links ("[Doctor](#/notes/34)") that no search listed. Beside `chat_pool`, which is at its cap."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.api import chat_named_links
from tessellate.api.chat_pool import named_rows
from tessellate.repo import notes as notes_repo

_NOTE_LINK = re.compile(r"\]\(#/notes/(\d+)\)")


def linked_rows(session: Session, text: str, have: set[int] = frozenset(), listed: list = ()) -> list:  # noqa: B006
    """The notes an answer's text links ("[Doctor](#/notes/34)") that Matching records does not list yet
    (L-chat-962): an answer the app wrote from a command or a date reader names its notes in its words
    and carried no grounding row, so the column read "No matching records" beside it. Never a private or
    deleted note, never one already in `have`.

    Then every other item the text links (`chat_named_links.item_rows`), never one of `listed`."""
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle

    ids = [i for i in dict.fromkeys(int(m) for m in _NOTE_LINK.findall(text or "")) if i not in have]
    found = [e for e in (notes_repo.find(session, i) for i in ids) if e is not None and not e.is_deleted and not e.is_private]
    shown = {(getattr(row, "kind", None), getattr(row, "id", None)) for row in listed}
    items = [row for row in chat_named_links.item_rows(session, text) if (row.kind, row.id) not in shown]
    return [*(to_out_bulk(session, found) if found else []), *items]


def named_events(session: Session, events) -> list:  # noqa: ANN001
    """A command's answer with the items its words name made links, as the last word said (`answer_final`)."""
    events = list(events)
    said = "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer")
    if (named := chat_named_links.link_names(session, said)) != said:
        events.append({"type": "answer_final", "text": named})
    return events


def listed_by(session: Session, events: list) -> list[dict]:
    """Matching records for an answer the app wrote with no search at all (a command's): the notes its
    grounding names, then the ones its words link (`linked_rows`, L-chat-962), as the lean rows a meta carries."""
    from tessellate.api.chat_meta import lean_row

    finals = [str(e.get("text") or "") for e in events if isinstance(e, dict) and e.get("type") == "answer_final"]
    text = finals[-1] if finals else "".join(str(e.get("delta") or "") for e in events if isinstance(e, dict) and e.get("type") == "answer")
    rows = named_rows(session, events)
    rows += linked_rows(session, text, {getattr(r, "id", None) for r in rows if getattr(r, "kind", None) is None}, rows)
    return [lean_row(r.model_dump(mode="json")) if hasattr(r, "model_dump") else r for r in rows]
