"""The answer a counting reader returns, and the numbers in it (moved out of `notebook_stats` so a
reader that `notebook_stats` itself asks, `activity`, can build one without importing it back)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from sqlalchemy import func

from tessellate.core.database import Entry


@dataclass(frozen=True)
class Measure:
    """One number an answer states: what kind of count it is, its value, and the label it was
    counted over (a tag, a window), so a test can recount it from the rows instead of reading prose."""

    kind: str
    value: int
    derived_from: str


#: The query each count is (`notebook_recount.recount` runs it again): the fact's label alone is
#: not one ("notes" in a "total" row, a tag named like a kind).
_SOURCES = {
    "note-count": {"notes": "notes"}, "document-count": {"documents": "documents"}, "tag-count": {"tags": "tags"},
    "category-count": {"categories": "categories"}, "word-count": {"words": "words", "notes": "notes"},
    "untagged": {"untagged": "untagged", "total": "notes"}, "orphans": {"unlinked": "unlinked", "total": "notes"},
    "board-count": {"boards": "boards", "mind maps": "maps"},
}


def source_of(kind: str, fact: dict) -> str:
    """The recountable query behind one count fact: the handler's own `source`, else the kind's label table,
    else a tag, category or word named by the fact ("tags", "categories" and "mention-count" kinds)."""
    label = str(fact.get("label", ""))
    if fact.get("source"):
        return str(fact["source"])
    if label in _SOURCES.get(kind, {}):
        return _SOURCES[kind][label]
    prefix = {"tag-count": "tag", "tags": "tag", "category-count": "category", "categories": "category", "mention-count": "mention"}.get(kind)
    return f"{prefix}:{label}" if prefix else f"label:{label}"


@dataclass
class StatAnswer:
    """One computed answer, ready to be spoken or rendered.

    `text` is a complete answer on its own, that is what makes this work with
    the model stopped. `facts` is the same information as rows, so a caller can
    render a list or hand the model something to phrase without re-parsing
    prose.
    """

    kind: str
    text: str
    facts: list[dict] = field(default_factory=list)
    #: One acting offer under the answer ({"kind": "open", "label", "surface"}).
    offer: dict | None = None

    def measures(self) -> list[Measure]:
        """The counts in `facts`, as `Measure`s of this answer's kind."""
        return [Measure(self.kind, int(f["count"]), source_of(self.kind, f)) for f in self.facts if isinstance(f.get("count"), int)]


def _visible(query, archived: bool = False):
    """Live notes only: binned and private notes are nobody's statistics, and
    an archived note is in no count unless the question asks for archived
    ones (`archived=True`, "how many archived notes").

    Private notes are excluded for the reason the rest of the app excludes
    them: a count that changes when a note is made private is a count that
    leaks what is in it.
    """
    #: `is_board` too: a mind map is an `Entry` whose text is its title, and
    #: "how many notes do I have" counted it (the Notes list does not).
    query = query.where(Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.is_board.is_(False))
    #: A draft and a blank note are in no other count either (`manager.count_notes`).
    query = query.where(Entry.is_draft.is_(False), func.trim(Entry.content, " \t\r\n") != "")
    return query if archived else query.where(Entry.archived_at.is_(None))


def _tags_of(raw: str) -> list[str]:
    try:
        parsed = json.loads(raw or "[]")
    except (ValueError, TypeError):
        return []
    return [str(tag).strip() for tag in parsed if str(tag).strip()] if isinstance(parsed, list) else []


def _plural(n: int, word: str) -> str:
    #: "10 categorys" was said in the overview (INBOX 801's NOTEBOOK STATS).
    #: "0 distinct tags" was said of nothing: none is "no", then the plural.
    if n == 1:
        return f"{n} {word}"
    if n == 0:
        return f"no {_plural(2, word)[2:]}"
    return f"{n} {word[:-1]}ies" if word.endswith("y") and word[-2:-1] not in "aeiou" else f"{n} {word}s"
