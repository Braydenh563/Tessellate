"""A table row read as label and column (L-chat-319, composer audit 2026-12-06 #3).

"How much can I bench" over a log kept as a table: the row whose first cell
names the lift, read cell by cell under its column, the newest column first
("Bench is 70 kg in the 26 Oct column"), never the row's figures run together
("Bench 55 kg 67.5 kg 70 kg"). Columns that are days are ordered by day;
otherwise the right-most filled cell is the newest, the way a log grows."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_doings, composer_lists

_ASK = re.compile(r"^how (?:much|many|heavy|far|long|fast)(?: [a-z]+)? (?:can|could|do|did) i (?P<s>[a-z ]+?)(?: now| these days| at the moment)?$")
_FILLER = frozenset({"the", "my", "a", "an", "now", "for", "in", "on", "at"})
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DAY = re.compile(r"^(\d{1,2})\s+([a-z]{3})[a-z]*$|^([a-z]{3})[a-z]*\s+(\d{1,2})$", re.I)


def _day(header: str) -> date | None:
    """"26 Oct" or "Oct 26" as an ordering key (the year does not matter in one table)."""
    m = _DAY.match(header.strip())
    if not m:
        return None
    day, month = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    return date(2000, _MONTHS.index(month.lower()[:3]) + 1, int(day)) if month.lower()[:3] in _MONTHS and 0 < int(day) < 32 else None


def _ordered(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The filled (column, value) pairs, newest first."""
    days = [_day(col) for col, _v in pairs]
    if all(days):
        return [p for _d, p in sorted(zip(days, pairs), key=lambda dp: dp[0], reverse=True)]
    return pairs[::-1]


def _row(views: list, obj: list[str]):  # noqa: ANN202
    """(view, sentence) of the first table row whose label names the thing asked."""
    for view in sorted(views, key=lambda v: v.rank):
        for s in view.sentences:
            if len(s.cells) > 2 and len(s.columns) == len(s.cells) and composer_doings._names(s.cells[0], obj):  # noqa: SLF001
                return view, s
    return None


def answer(out, tokens: list[str], views: list) -> bool:  # noqa: ANN001
    """Say the row's newest value under its column, then the ones before it."""
    m = _ASK.match(" ".join(tokens).replace("?", "").strip())
    obj = [w for w in (m.group("s").split() if m else []) if w not in _FILLER]
    got = _row(views, obj) if obj else None
    if got is None:
        return False
    view, s = got
    pairs = _ordered([(col, val) for col, val in zip(s.columns[1:], s.cells[1:]) if val])
    if not pairs:
        return False
    (col, val), before = pairs[0], pairs[1:]
    line = f"{s.cells[0]} is {val} in the {col} column of {composer_doings._source(view)}"  # noqa: SLF001
    if before:
        line += "; before that " + ", ".join(f"{v} ({c})" for c, v in before[:4])
    out.lines.append(line + ".")
    composer_lists._cite(out, view, s, out.lines[-1])  # noqa: SLF001
    return True
