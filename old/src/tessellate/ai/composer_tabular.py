"""The cheapest, highest, newest row of a table in a note (L-chat-749, deep audit composer C-21).

"Which car is the cheapest" over a note holding `| Car | Year | Price |` is a question about a column, not a
sentence: the rows are read with their headers, the column the word names (a price word reads the price
column) is ranked, and the row said. A turn with no table on the subject returns False and the ordinary readers answer.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer, composer_items, composer_lists
from tessellate.core.lazyre import lazy_compile

#: word -> (direction, header hint); a word with no hint takes the last number column that is not a year.
_WORDS = {
    "cheapest": ("low", "price"), "least expensive": ("low", "price"), "dearest": ("high", "price"), "priciest": ("high", "price"),
    "most expensive": ("high", "price"), "highest": ("high", ""), "lowest": ("low", ""), "biggest": ("high", ""), "largest": ("high", ""),
    "smallest": ("low", ""), "longest": ("high", ""), "shortest": ("low", ""), "heaviest": ("high", ""), "lightest": ("low", ""),
    "fastest": ("high", ""), "slowest": ("low", ""), "oldest": ("low", "year"), "newest": ("high", "year"),
}
_SUPER = "|".join(sorted(_WORDS, key=len, reverse=True))
_WHICH = lazy_compile(rf"^which (?P<noun>[a-z][a-z' -]{{1,30}}?) (?:is|are|was|has|costs?) (?:the |my |our )?(?P<w>{_SUPER})$", re.I)
_WHAT = lazy_compile(rf"^what(?: is|'s|s)? (?:the |my |our )?(?P<w>{_SUPER}) (?P<noun>[a-z][a-z' -]{{1,30}})$", re.I)
_HINTS = {"price": r"price|cost|amount|fee|rent|total|\$|£|€", "year": r"year|date|age|built|made"}
_ANY = ("highest", "lowest")
_NUMBER = re.compile(r"^[^\d-]{0,2}(-?\d[\d,]*(?:\.\d+)?)\s*(?:[a-z%]{0,6})$", re.I)


def _number(cell: str) -> float | None:
    m = _NUMBER.match(cell.strip())
    return float(m.group(1).replace(",", "")) if m else None


def _body(table: dict) -> list:
    """The rows that are things: a Total or Sum row sums the others and is never the cheapest or the highest (L-chat-1109)."""
    return [r for r in table["rows"] if not (r and re.match(r"^(?:(?:grand |sub)?(?:total|sum)s?\b|(?:average|mean)s?$)", r[0].strip().strip("*"), re.I))]


def _column(table: dict, hint: str, word: str) -> int | None:
    """The column to rank: the header the word names, else the last column of numbers that is not a year."""
    rows = _body(table)
    numeric = [i for i in range(len(table["head"])) if rows and all(i < len(r) and _number(r[i]) is not None for r in rows)]
    if hint:
        named = [i for i in numeric if re.search(_HINTS[hint], table["head"][i], re.I)]
        return named[0] if named else None
    #: "highest" and "lowest" fit any figure; a size word ("biggest") never reads a price column.
    skip = _HINTS["year"] if word in _ANY else f"{_HINTS['year']}|{_HINTS['price']}"
    plain = [i for i in numeric if not re.search(skip, table["head"][i], re.I)]
    return plain[-1] if plain else None


def _tables(views: list, noun: str) -> list[tuple[object, dict]]:
    wanted = [composer._stem(w) for w in composer._words(noun)]  # noqa: SLF001
    found = []
    for v in views:
        if not wanted or not all(composer._holds(w, v.title_words | v.words) for w in wanted):  # noqa: SLF001
            continue
        found += [(v, t) for t in composer_items.extract(str(v.note.get("content") or "")) if t["kind"] == "table" and len(t["rows"]) >= 2]
    return found


def answer(out, asked: str, views: list, today: date) -> bool:  # noqa: ANN001, ARG001
    """The row a superlative picks from a table in the notes, said with its figure and cited; False when no table fits."""
    q = " ".join(composer_lists._q(asked).split())  # noqa: SLF001
    m = _WHICH.match(q) or _WHAT.match(q)
    if m is None:
        return False
    word = m.group("w").lower()
    direction, hint = _WORDS[word]
    for view, table in _tables(views, m.group("noun")):
        col = _column(table, hint, word)
        if col is None:
            continue
        rows = _body(table)
        if len(rows) < 2:
            continue
        ranked = sorted(rows, key=lambda r: _number(r[col]) or 0.0, reverse=direction == "high")
        if len(ranked) > 1 and _number(ranked[0][col]) == _number(ranked[1][col]):
            continue
        row = ranked[0]
        figure = f"{table['head'][col].lower()} {row[col]}" if table["head"][col] else row[col]
        said = f"{row[0]} is the {word} {m.group('noun').strip().lower()} in your {composer_lists._title(view)} note, with {figure}."  # noqa: SLF001
        out.lines.append(said[0].upper() + said[1:])
        sentence = next((s for s in view.sentences if row[0] in (s.text or "") and row[col] in (s.text or "")), None)
        if sentence is not None:
            composer_lists._cite(out, view, sentence, said)  # noqa: SLF001
        return True
    return False
