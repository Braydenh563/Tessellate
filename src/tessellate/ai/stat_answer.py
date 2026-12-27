"""The answer a counting reader returns, and the numbers in it: its own module, so a reader that
`notebook_stats` itself asks, `activity`, can build one without importing it back."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import func, or_, select

from tessellate.core.database import Category, Entry
from tessellate.core.listing import numbered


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


def shown_categories(query):
    """A query over categories, without the ones only private or binned notes are filed in: their number and names
    tell of them. One nothing was ever filed in stays."""
    filed = select(Entry.category_id).where(Entry.category_id.is_not(None))
    shown = filed.where(Entry.is_private.is_(False), Entry.is_deleted.is_(False), Entry.deleted_at.is_(None))
    return query.where(or_(Category.id.notin_(filed), Category.id.in_(shown)))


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


def _plural(n: int, word: str) -> str:
    #: "0 distinct tags" was said of nothing: none is "no", then the plural.
    return numbered(n, word) if n else f"no {numbered(0, word)[2:]}"
