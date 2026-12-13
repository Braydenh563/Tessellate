"""The answer a counting reader returns, and the numbers in it (moved out of `notebook_stats` so a
reader that `notebook_stats` itself asks, `activity`, can build one without importing it back)."""

from __future__ import annotations

from dataclasses import dataclass, field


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
