"""Why a note sits in the Also panel ("Elsewhere in your notebook:"), L-chat-494.

The panel lists the notes linked to the ones an answer cited. Each says why:
the link's own stored reason first, else a tag both carry, else a person both
name, else that both were written the same day, else the cited note it is
linked to. A date list or a count list carries no panel: it answered "which
notes" already, and a linked note outside the window reads as a wrong row.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core.database import plain_reason
from tessellate.entry.manager import tags_from_json
from tessellate.repo import entities as entities_repo
from tessellate.repo import relations as relations_repo
from tessellate.repo import visible_notes

#: The shapes that answer "which notes" by date or by number (L-chat-494).
LIST_SHAPES = frozenset({"recall", "count", "digest:count", "digest:recall", "digest:recent"})
_REASON_CHARS = 80


def no_panel(result: dict) -> bool:
    """A date list or a count list: the answer is the list, nothing beside it."""
    return result.get("shape") in LIST_SHAPES


def items(session: Session, cited: set[int], name_of, limit: int) -> list[dict]:  # noqa: ANN001
    """The related row's notes, newest link first, each with its `reason`; `name_of(id)` names a note."""
    pairs = [p for p in linked(session, cited) if visible_notes.content_of(session, p[0]) is not None][:limit]
    why = reasons(session, pairs, name_of)
    return [{"kind": "note", "id": other, "label": name_of(other), "reason": why[other]} for other, _, _ in pairs]


def linked(session: Session, cited: set[int]) -> list[tuple[int, int, str | None]]:
    """(other, the cited note it is linked to, stored reason), newest link first, each other once."""
    out: dict[int, tuple[int, int, str | None]] = {}
    for a, b, reason in relations_repo.reasons_touching(session, cited):
        for other, mine in ((a, b), (b, a)):
            if other not in cited and mine in cited and other not in out:
                out[other] = (other, mine, reason)
    return list(out.values())


def reasons(session: Session, pairs: list[tuple[int, int, str | None]], name_of) -> dict[int, str]:  # noqa: ANN001
    """`{other: reason}` for each (other, cited, stored reason); `name_of(id)` names a cited note."""
    ids = {n for other, mine, _ in pairs for n in (other, mine)}
    facets = visible_notes.facets(session, ids)
    people = _people(session, list(ids))
    out: dict[int, str] = {}
    for other, mine, stored in pairs:
        out[other] = (
            _stored(stored)
            or _shared_tag(facets.get(mine), facets.get(other))
            or _shared_person(people.get(other, {}), people.get(mine, {}))
            or _same_day(facets.get(other), facets.get(mine))
            or f"Linked to “{name_of(mine)}”"
        )
    return out


def _stored(reason: str | None) -> str:
    text = " ".join((plain_reason(reason) or "").split()).rstrip(".")
    if len(text) > _REASON_CHARS:
        text = text[: _REASON_CHARS - 1].rstrip() + "…"
    return text[:1].upper() + text[1:]


def _shared_tag(a, b) -> str:  # noqa: ANN001
    if not (a and b):
        return ""
    theirs = {t.casefold() for t in tags_from_json(b[0])}
    tag = next((t for t in tags_from_json(a[0]) if t.casefold() in theirs), None)
    return f"Shares the tag “{tag}”" if tag else ""


def _people(session: Session, ids: list[int]) -> dict[int, dict[int, str]]:
    """`{note: {entity: name}}` for the people each note names."""
    pairs = entities_repo.mention_pairs(session, ids)
    found = entities_repo.by_ids(session, sorted({e for e, _ in pairs}))
    out: dict[int, dict[int, str]] = {}
    for entity_id, note in pairs:
        entity = found.get(entity_id)
        if entity is not None and entity.kind == "person":
            out.setdefault(note, {})[entity_id] = entity.name
    return out


def _shared_person(a: dict[int, str], b: dict[int, str]) -> str:
    both = [name for eid, name in a.items() if eid in b]
    return f"Also names {both[0]}" if both else ""


def _same_day(a, b) -> str:  # noqa: ANN001
    if a and b and a[1] is not None and b[1] is not None and a[1].date() == b[1].date():
        return "Written the same day"
    return ""
