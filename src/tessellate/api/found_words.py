"""What a page's search box found, as clauses on the page's own rows (L-general-10653, L-timeline-10650).

The Library and the Timeline list their own kinds their own way; which rows hold the words is the one search's answer
(`search.engine.matches`), so the same words find the same things there as in Find.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from tessellate.search import engine, index_core, index_read, matched, query, search_manager


def _sources(model: type) -> list[str]:
    """Where the index keeps this table's rows: a document is in one of three, by its type."""
    return [source.name for source in index_core._BY_MODEL.get(model, ())]  # noqa: SLF001


PLAIN_WORD = re.compile(r"[^\W\d_][\w'-]*")


def corrected_query(session: Session, q: str) -> str:
    """`q` with each plain word swapped for the nearest word in the notes.

    Operators (`tag:x`, `-word`, quoted phrases) are left as typed: a filter
    is a statement, not a guess, and correcting one would change what it
    says. The correction itself is `search_manager._corrected_terms`, the
    one Ask uses, so the three boxes agree on what a typo finds.
    """
    if '"' in q:
        return q
    #: "Reminders about" names a kind; it is not a word to look for in the notes.
    if lead := query.kind_lead(q):
        return lead + corrected_query(session, q[len(lead):])
    tokens = q.split()
    #: The words the search itself matches on: "last-writer-wins" is three, and read as one it was "corrected" to "last".
    words = list(dict.fromkeys(word for token in tokens if PLAIN_WORD.fullmatch(token) for word in query.search_terms(token)))
    if not words:
        return q
    fixed = dict(zip(words, search_manager._corrected_terms(session, words), strict=True))  # noqa: SLF001
    #: Only a word the notes did not hold is swapped, and the others keep their own spelling
    #: ("Harbor" stays "Harbor"): the box said "corrected" for a query nothing had changed.
    #: A short word with a capital is a name, one letter from dozens: "Theo" is not a note's "tho".
    names = {token.lower() for token in tokens if len(token) < 5 and token[0].isupper()}
    swapped = {word: other for word, other in fixed.items() if other != word and word not in names}
    return " ".join(
        re.sub(r"\w+", lambda m: swapped.get(m.group().lower(), m.group()), token) if PLAIN_WORD.fullmatch(token) else token
        for token in tokens
    )


def read_as(q: str, asked: query.Understood, of_kind: frozenset[bool]) -> list[str]:
    """What a box took the first and last words for, where they were not searched for: a kind, a bare month. `of_kind`:
    whether each thing found is of that kind. A note called "Documents for the visa" beside documents is neither line."""
    said = []
    if asked.kind_said and len(of_kind) == 1:
        said.append(f"Only {asked.kind_said}." if True in of_kind else f"No {asked.kind_said} say that, so this is everything.")
    if of_kind and asked.since and not asked.unsure and asked.when_phrase.lower() not in q.lower():
        said.append(f"Only from {asked.since:%B %Y}.")
    return said


class FoundWords:
    """The things that hold a box's words. Only an empty box narrows nothing."""

    def __init__(self, session: Session, q: str) -> None:
        self.session = session
        #: A pasted passage is read by its ask and its distinctive words, as Find reads it.
        self.q = search_manager.clip_query(session, q.strip())
        self.matches = engine.matches(session, self.q) if self.q else None
        self.narrows = self.matches is not None
        self.terms = list(dict.fromkeys(self.matches.terms)) if self.narrows else []
        self._ids: dict[type, tuple[frozenset[int], str]] = {}
        self._any_word = matched.Finder(self.terms)
        self._finders = [matched.Finder([term]) for term in self.terms]

    @property
    def everywhere(self) -> int | None:
        """How many things of every kind hold the words: what Find lists."""
        return len(self.matches.keys) if self.narrows else None

    @property
    def corrected(self) -> str:
        """The words these were found for when a slip was put right ("boilr" is "boiler"), as Find says it; else ""."""
        read = corrected_query(self.session, self.q) if self.narrows and self.matches.respelled else ""
        return "" if read.lower() == self.q.lower() else read

    @property
    def notices(self) -> list[str]:
        """What the words asked for that nothing answers, as Find says it."""
        if not self.narrows:
            return []
        asked = self.matches.understood
        return [*read_as(self.q, asked, self.matches.of_kind), *asked.notices]

    def elsewhere(self, *models: type) -> dict[str, int]:
        """What holds the words and is not kept in these tables, by kind: what a page has no place for, so that it can
        say Find has it."""
        if not self.narrows:
            return {}
        here = {source for model in models for source in _sources(model)}
        return dict(Counter(kind for kind, source, _ref in self.matches.keys if source not in here))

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
        if not self.narrows or not (asked := self.matches.understood).filters["kind"]:
            return False
        return not asked.kind_said or True in self.matches.of_kind

    def said_in(self, *texts: str | None) -> bool:
        """Whether every word looked for is in these, for a thing the index does not hold (a tag, the bin). One kind
        asked for by name is only that kind."""
        if not self.narrows:
            return True
        text = "\n".join(text for text in texts if text)
        enough = any if self.matches.understood.any_word else all
        return bool(self._finders) and not self.of_one_kind and enough(one.first(text) >= 0 for one in self._finders)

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
