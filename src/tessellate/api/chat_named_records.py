"""Matching records lists every note the answer links (L-chat-1100).

The Ask tab draws its Matching records column from `raw_results` of the last `meta` event of a
turn. Paths that write an answer without a search (slash commands, counts, "oldest note", a dated
list) link notes in the text and sent a meta with no rows for them, so the composer stood alone
beside "No matching records". One place, after the answer is settled, reads the `#/notes/N` links
in its words and sends the rows that are missing, as a second full meta (the shape the composed
reply already uses), so no path has to remember."""

from __future__ import annotations

import re
from collections.abc import Callable

from sqlalchemy.orm import Session

from tessellate.api.chat_meta import lean_row
from tessellate.api.entry_out import to_out_bulk
from tessellate.repo import notes as notes_repo

_LINK = re.compile(r"\]\(#/notes/(\d+)\)")


def linked_ids(text: str) -> list[int]:
    """The note ids an answer links, in the order it names them, each once."""
    return list(dict.fromkeys(int(n) for n in _LINK.findall(text or "")))


def _shown(prepared: dict) -> list:
    """The rows the first meta sent: none for a tool read, whose answer is not a search (`_meta_event`)."""
    return [] if prepared.get("tool_read") else list(prepared["raw_results"])


def missing_rows(session: Session, shown: list, text: str) -> list:
    """Rows for the notes `text` links that `shown` lacks; never a private or deleted note."""
    have = {r.id for r in shown if getattr(r, "kind", None) in (None, "note")}
    found = [e for e in (notes_repo.find(session, i) for i in linked_ids(text) if i not in have) if e is not None and not e.is_deleted and not e.is_private]
    return list(to_out_bulk(session, found)) if found else []


def named_records_events(session: Session, prepared: dict, text: str, first_meta: Callable[[], dict]) -> list[dict]:
    """[] when the records already hold every linked note, else the first meta again with the
    linked notes added (and `prepared` updated, so the saved turn lists them too)."""
    if prepared.get("quiz_turn"):
        return []
    shown = _shown(prepared)
    rows = missing_rows(session, shown, text)
    if not rows:
        return []
    prepared.update(raw_results=[*shown, *rows])
    return [{**first_meta(), "raw_results": [lean_row(r.model_dump(mode="json")) for r in prepared["raw_results"]]}]


def rows_for(session: Session, events: list[dict]) -> list[dict]:
    """The records of a turn the app answers whole (`chat_said._composed_lines`): the notes its
    answer events link, as lean rows for the one meta it sends."""
    text = "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer")
    return [lean_row(r.model_dump(mode="json")) for r in missing_rows(session, [], text)]
