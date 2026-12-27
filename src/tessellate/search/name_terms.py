"""A person's other names, in both searches: "genevieve" finds the note that says "Gen came over".

`asked` reads who the query names and sets, for that search only, the other ways to write each word
(`variants.NAMES`, which `variants.fts_group` adds to the word as it does a spelling). A name that is an
ordinary word too ("Buddy") cannot join the whole index: "the buddy system" is no Benedict. `widened` matches
once more with it and keeps only the notes the entity table already says name that person, which
`entry/name_matching.py` decided by the rules in `entry/people_names.py`.

A verb the query says is still going ("how have I been sleeping") asks for its past the same way."""

from __future__ import annotations

import functools
import re
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import variants
from tessellate.core.database import EntityMention
from tessellate.entry import people_names
from tessellate.search.index_store import ENTRY_KINDS


@dataclass
class _Asked:
    plain: dict[str, tuple[str, ...]] = field(default_factory=dict)
    ordinary: dict[str, tuple[str, ...]] = field(default_factory=dict)
    note_ids: frozenset[int] = frozenset()


_NONE = _Asked()
_ASKED: ContextVar[_Asked] = ContextVar("asked_names", default=_NONE)


def _joins(name: str) -> bool:
    """Whether a name can be asked of the whole index: a short one can ("gen" is a word of its own there)."""
    return people_names.kind_of(name) in ("plain", "short")


def _add(found: _Asked, person: people_names.Person) -> None:
    """Each word of the person's names, with the other ways to say them."""
    said = [" ".join(re.findall(r"[^\W_]+", name)) for name in person.said]
    for word in {w.casefold() for name in said for w in name.split()}:
        others = [name for name in said if name.casefold() != word]
        found.plain[word] = tuple(name for name in others if _joins(name))
        found.ordinary[word] = tuple(name for name in others if not _joins(name))


def _read(session: Session, query: str) -> _Asked:
    people = people_names.book(session).named_in(query)
    going = variants.verbs_going(query)
    if not people:
        return _Asked(plain=going) if going else _NONE
    found = _Asked(plain=going)
    for person in people:
        _add(found, person)
    found.ordinary = {word: names for word, names in found.ordinary.items() if names}
    if found.ordinary:
        named = select(EntityMention.entry_id).where(EntityMention.entity_id.in_([person.id for person in people]))
        found.note_ids = frozenset(session.scalars(named))
    return found


def asked(search: Callable) -> Callable:
    """Runs `search(session, query, ...)` with the names the query says set."""

    @functools.wraps(search)
    def with_names(session: Session, query: str, *args, **kwargs):  # noqa: ANN202
        found = _read(session, query)
        held, names = _ASKED.set(found), variants.NAMES.set(found.plain)
        try:
            return search(session, query, *args, **kwargs)
        finally:
            variants.NAMES.reset(names)
            _ASKED.reset(held)

    return with_names


def _again(match: Callable[[], object]) -> object | None:
    """The same match with the ordinary-word names too, or None when the query has none."""
    found = _ASKED.get()
    if not found.ordinary or not found.note_ids:
        return None
    both = {word: (*found.plain.get(word, ()), *names) for word, names in found.ordinary.items()}
    token = variants.NAMES.set({**found.plain, **both})
    try:
        return match()
    finally:
        variants.NAMES.reset(token)


def widened(match: Callable[..., dict]) -> Callable[..., dict]:
    """For a match that answers `{note id: score}`."""

    @functools.wraps(match)
    def both(*args, **kwargs) -> dict:  # noqa: ANN002, ANN003
        first, ids = match(*args, **kwargs), _ASKED.get().note_ids
        more = _again(lambda: match(*args, **kwargs)) or {}
        return {**{i: score for i, score in more.items() if i in ids}, **first}

    return both


def more_rows(rows: list[dict], match: Callable[[], list[dict]]) -> list[dict]:
    """The same for the engine's rows of every kind, best first as they came."""
    ids, have = _ASKED.get().note_ids, {(row["kind"], row["ref_id"]) for row in rows}
    more = [r for r in _again(match) or [] if r["kind"] in ENTRY_KINDS and r["ref_id"] in ids and (r["kind"], r["ref_id"]) not in have]
    return sorted([*rows, *more], key=lambda row: row["score"]) if more else rows
