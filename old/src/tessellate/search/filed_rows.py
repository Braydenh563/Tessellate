"""What the search asks about where a thing is filed: its category, its tags and its properties.

One place for every kind (L-general-4609, L-general-4637). The index row holds the tags as words; a
category and a property are read from their own tables, as the exact set of index rows that have them,
and that set narrows the query before its limit: filtered after it, `cat:Work` alone could only find
the notes among the newest few.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry, EntryCategory, EntryProperty
from tessellate.core.filed import Filed
from tessellate.search import index_core
from tessellate.search.index_core import SLOT_STRIDE

#: Between what a file's own type says and what its owner tagged it: "png | beach holiday".
MARK = " | "

#: `name:value`, `-name:value` and `name:>3`; a name or a value of more than one word in quotes.
_PROPERTY = re.compile(r'(?<!\S)(-?)(?:"([^":]{1,60})"|(\w[\w-]{0,59})):(<=|>=|<|>|=)?(?:"([^"]*)"|([^\s"]+))')


def words(kind_words: str, obj) -> str:  # noqa: ANN001
    """The tags column of a document's, a file's or a recording's index row."""
    tags = " ".join(_loaded(getattr(obj, "tags", None), list))
    return f"{kind_words}{MARK}{tags}" if tags else kind_words


def property_lines(obj) -> str:  # noqa: ANN001
    """Its properties as words, so "Lisbon" finds the picture whose Place says so."""
    return "\n".join(f"{name}: {value}" for name, value in _loaded(getattr(obj, "properties", None), dict).items())


def _loaded(raw, shape):  # noqa: ANN001, ANN202
    try:
        value = json.loads(raw or "null")
    except (TypeError, ValueError):
        value = None
    return value if isinstance(value, shape) else shape()


def own_tags(row) -> str:  # noqa: ANN001
    """The tags a person put on an index row, less the words its type put there."""
    held = str(row["tags"] or "")
    source = index_core._SOURCES.get(row["source"])  # noqa: SLF001
    if source is None or not issubclass(source.model, Filed):
        return held
    return held.partition(MARK)[2]


@dataclass(frozen=True)
class Asked:
    """One `name:value` of a query."""

    name: str
    compare: str
    value: str
    without: bool


def names_in_use(session: Session) -> set[str]:
    """Every property name on anything, lower case."""
    names = {str(key).casefold() for key in session.scalars(select(EntryProperty.key).distinct())}
    for model in Filed.__subclasses__():
        for raw in session.scalars(select(model.properties).where(model.properties.not_in(("", "{}")))):
            names.update(str(name).casefold() for name in _loaded(raw, dict))
    return names


def take_properties(session: Session, q: str, reserved: tuple[str, ...] = ()) -> tuple[str, list[Asked]]:
    """Lift each `name:value` whose name is a property in use out of a query: the rest, and what was asked.
    A name the search already reads (`tag:`, `kind:`) stays the search's own."""
    if ":" not in q or not _PROPERTY.search(q):
        return q, []
    known, asked = names_in_use(session) - set(reserved), []

    def take(match: re.Match) -> str:
        name = (match.group(2) or match.group(3)).strip().casefold()
        if name not in known:
            return match.group(0)
        value = match.group(5) if match.group(5) is not None else match.group(6)
        asked.append(Asked(name, match.group(4) or "", value.strip(), bool(match.group(1))))
        return " "

    return _PROPERTY.sub(take, q), asked


def _number(value: str) -> float | None:
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


_ORDER = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "=": lambda a, b: a == b}


def says(held: str, asked: Asked) -> bool:
    """Whether one held value answers `name:value`: two numbers by size, a day by its date (written year first,
    so it sorts as text), and words by holding them."""
    have, want = _number(held), _number(asked.value)
    if have is not None and want is not None:
        return _ORDER[asked.compare or "="](have, want)
    left, right = held.strip().casefold(), asked.value.casefold()
    if asked.compare:
        return _ORDER[asked.compare](left[: len(right)], right) if left else False
    return right in left


def _rowids(model: type, ids) -> set[int]:  # noqa: ANN001
    """The index rows of these things, in every source of their table."""
    slots = [source.slot * SLOT_STRIDE for source in index_core._BY_MODEL.get(model, ())]  # noqa: SLF001
    return {slot + int(ref_id) for ref_id in ids for slot in slots}


def _with_property(session: Session, asked: Asked) -> set[int]:
    pairs = session.execute(select(EntryProperty.entry_id, EntryProperty.key, EntryProperty.value))
    found = _rowids(Entry, {i for i, key, value in pairs if key.casefold() == asked.name and says(value, asked)})
    for model in Filed.__subclasses__():
        rows = session.execute(select(model.id, model.properties).where(model.properties.not_in(("", "{}"))))
        found |= _rowids(model, [
            row_id for row_id, raw in rows
            if any(str(name).casefold() == asked.name and says(str(value), asked) for name, value in _loaded(raw, dict).items())
        ])
    return found


def _filed_under(session: Session, names: list[str]) -> set[int]:
    """Everything in a category of one of these names, or in one under it (`Uni` holds `Uni/Biology`)."""
    wanted = [name.casefold() for name in names]
    ids = [
        category_id for category_id, name in session.execute(select(Category.id, Category.name))
        if any(str(name).casefold() == want or str(name).casefold().startswith(f"{want}/") for want in wanted)
    ]
    if not ids:
        return set()
    notes = {*session.scalars(select(Entry.id).where(Entry.category_id.in_(ids))),
             *session.scalars(select(EntryCategory.entry_id).where(EntryCategory.category_id.in_(ids)))}
    found = _rowids(Entry, notes)
    for model in Filed.__subclasses__():
        found |= _rowids(model, session.scalars(select(model.id).where(model.category_id.in_(ids))))
    return found


def narrowed(session: Session, asked, categories: list[str], properties: list[Asked]):  # noqa: ANN001, ANN201
    """`asked` with the index rows its categories and properties leave (`only`) and rule out (`drop`)."""
    kept = [_filed_under(session, categories)] if categories else []
    drop = _filed_under(session, asked.without_categories) if asked.without_categories else set()
    for one in properties:
        rows = _with_property(session, one)
        if one.without:
            drop |= rows
        else:
            kept.append(rows)
    if not kept and not drop:
        return asked
    return replace(asked, only=frozenset(set.intersection(*kept)) if kept else None, drop=frozenset(drop))


def narrow_sql(sql: list[str], params: dict, asked) -> None:  # noqa: ANN001
    """`only` and `drop` as part of the index query, before its limit."""
    for name, rows, test in (("only", asked.only, "IN"), ("drop", asked.drop or None, "NOT IN")):
        if rows is not None:
            sql.append(f"AND search_rows.rowid {test} (SELECT value FROM json_each(:{name}))")
            params[name] = json.dumps(sorted(rows))


def kept_rows(rows: list, asked) -> list:  # noqa: ANN001
    """The same for rows that came another way (by meaning), which that query never saw."""
    return [row for row in rows if (asked.only is None or row["rowid"] in asked.only) and row["rowid"] not in asked.drop]
