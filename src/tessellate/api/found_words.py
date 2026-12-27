"""What a page's search box found, as clauses on the page's own rows (L-general-10653, L-timeline-10650).

The Library and the Timeline list their own kinds their own way; which rows hold the words is the one search's answer
(`search.engine.matches`), so the same words find the same things there as in Find.
"""

from __future__ import annotations

import json

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from tessellate.search import engine, index_core, index_read, matched

def _sources(model: type) -> list[str]:
    """Where the index keeps this table's rows: a document is in one of three, by its type."""
    return [source.name for source in index_core._BY_MODEL.get(model, ())]  # noqa: SLF001


class FoundWords:
    """The things that hold a box's words. An empty box, or one that names nothing yet ("the"), narrows nothing."""

    def __init__(self, session: Session, q: str) -> None:
        self.session = session
        self.matches = engine.matches(session, q) if q.strip() else None
        self.narrows = bool(self.matches and self.matches.asked)
        self.terms = list(self.matches.terms) if self.narrows else []
        self._ids: dict[type, tuple[frozenset[int], str]] = {}
        self._any_word = matched.Finder(self.terms)
        self._finders = [matched.Finder([term]) for term in self.terms]

    @property
    def everywhere(self) -> int | None:
        """How many things of every kind hold the words: what Find lists."""
        return len(self.matches.keys) if self.narrows else None

    def _held(self, model: type) -> tuple[frozenset[int], str]:
        """The ids found in this table, and the same as one bound value: an answer asks for a table several times."""
        if model not in self._ids:
            ids = frozenset().union(*(self.matches.by_source.get(source, ()) for source in _sources(model)))
            self._ids[model] = (ids, json.dumps(sorted(ids)))
        return self._ids[model]

    def ids(self, model: type) -> frozenset[int]:
        return self._held(model)[0]

    def among(self, statement: Select, model: type) -> Select:
        """`statement` with only the rows of `model` that were found."""
        if not self.narrows:
            return statement
        #: One bound value however many were found: a common word is in more notes than SQLite takes parameters.
        listed = func.json_each(self._held(model)[1]).table_valued("value")
        return statement.where(model.id.in_(select(listed.c.value)))

    def holds(self, model: type, row_id: int) -> bool:
        return not self.narrows or row_id in self.ids(model)

    @property
    def of_one_kind(self) -> bool:
        """Whether a kind was asked for by name ("documents about X")."""
        return self.narrows and bool(self.matches.understood.filters["kind"])

    def said_in(self, *texts: str | None) -> bool:
        """Whether every word looked for is in these, for a thing the index does not hold (a tag, the bin). One kind
        asked for by name is only that kind."""
        if not self.narrows:
            return True
        text = "\n".join(text for text in texts if text)
        return bool(self._finders) and not self.of_one_kind and all(one.first(text) >= 0 for one in self._finders)

    def first_in(self, texts: list[str]) -> int | None:
        """Which of `texts` holds the words: the first with all of them, else with any."""
        if not self._finders:
            return None
        said = [sum(one.first(text) >= 0 for one in self._finders) for text in texts]
        return said.index(max(said)) if any(said) else None

    def quote(self, text: str, length: int) -> str:
        """`text` for a card that shows its first `length` characters: from just before the words when they come later."""
        if not self.terms or (at := self._any_word.first(text)) < length:
            return text
        return "\u2026" + text[text.rfind(" ", 0, at - length // 3) + 1 :]

    def reasons(self, model: type, ids: list[int]) -> dict[int, str]:
        """The line that holds the words in each of these, as Find quotes it."""
        if not self.narrows:
            return {}
        rows = index_read.of_sources(self.session, _sources(model), ids)
        return {row["ref_id"]: engine.quoted(row, self.terms) for row in rows}
