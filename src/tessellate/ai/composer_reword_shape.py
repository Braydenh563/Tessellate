"""A given text set out another way: rows of a table, a numbered list, bullets made of what a sentence lists (L-chat-8402)."""

from __future__ import annotations

import re

from tessellate.ai.composer_request import Request
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER

_DAY = re.compile(rf"^(?:on )?(?P<at>(?:{WEEKDAY_ALT_LOWER}|today|tomorrow)s?)\b[\s:,-]*(?P<rest>.+)$", re.I)
_CLOCK = re.compile(r"^(?P<rest>.+?)[\s,]*(?:\bat |@ ?)?(?P<at>\d{1,2}(?:[:.]\d\d)? ?(?:am|pm)|\d{1,2}[:.]\d\d|noon|midday|midnight)$", re.I)
_COST = re.compile(r"^(?P<rest>.+?)[\s:,-]*(?P<at>[£$€] ?\d[\d,.]*|\d[\d,.]* ?(?:quid|pounds|euros|dollars|p))$", re.I)
_AMOUNT = re.compile(r"^(?P<rest>.+?)[\s:,-]*(?P<at>\d[\d,.]* ?%?(?: ?(?:kg|g|ml|l|km|m|cm|miles?|hours?|hrs?|mins?|minutes?|years?|days?))?)$", re.I)
_NAMED = re.compile(r"^(?P<at>[^:=]{1,40}?)\s*(?::|=| - )\s*(?P<rest>.+)$")
#: (the column's heading, how a cell of it is read, what the other column is then called)
_SPLITS = (("Time", _CLOCK, "What"), ("Cost", _COST, "Item"), ("Amount", _AMOUNT, "Item"))


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _rows(text: str) -> list[str]:
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", x).strip() for x in text.split("\n") if x.strip()]
    if len(lines) > 1:
        return lines
    cut = ";" if ";" in text else ","
    return [p for part in re.split(rf"\s*{cut}\s*", text.strip().rstrip(".")) if (p := re.sub(r"^(?:and|then) ", "", part.strip(), flags=re.I))]


def table(request: Request) -> str:
    """The rows and columns the text already holds; "" when its parts are of no one shape, so another reader has it."""
    rows = _rows(request.given)
    if len(rows) < 2:
        return ""
    if all("," in row or "\t" in row for row in rows):
        return _as_split(rows)
    heads, left, rows = _first_column(rows)
    name, cells, other = _last_column(rows, bool(heads))
    if not (heads or name):
        return ""
    heads += [other if not heads or heads[0] == "Day" else "Detail"] + ([name] if name else [])
    return _drawn(heads, [([left[i]] if left else []) + [_up(what)] + ([at] if name else []) for i, (what, at) in enumerate(cells)])


def _as_split(rows: list[str]) -> str:
    """Rows already parted by commas or tabs, the first of them the headings."""
    cells = [[c.strip() for c in re.split(r"[,\t]", row)] for row in rows]
    return _drawn(cells[0], cells[1:]) if len({len(c) for c in cells}) == 1 else ""


def _first_column(rows: list[str]) -> tuple[list[str], list[str], list[str]]:
    """(its heading, its cells, what is left of each row) when every row opens on a day or on a name and a colon."""
    if all(days := [_DAY.match(row) for row in rows]):
        return ["Day"], [_up(d["at"].lower()) for d in days], [d["rest"].strip() for d in days]
    if all(named := [_NAMED.match(row) for row in rows]):
        return ["Item"], [_up(n["at"].strip()) for n in named], [n["rest"].strip() for n in named]
    return [], [], rows


def _last_column(rows: list[str], led: bool) -> tuple[str, list[tuple[str, str]], str]:
    """(the heading of a last column most rows have, each row in two, what the first of the two is called)."""
    for name, pattern, other in _SPLITS:
        found = [pattern.match(row) for row in rows]
        if all(found) or led and sum(map(bool, found)) * 2 > len(rows):
            return name, [(f["rest"].strip(" ,:-"), f["at"]) if f else (row, "") for f, row in zip(found, rows)], other
    return "", [(row, "") for row in rows], "What"


def _drawn(heads: list[str], rows: list[list[str]]) -> str:
    cells = [heads, ["---"] * len(heads), *rows]
    return "\n".join("| " + " | ".join(c.replace("|", "/") for c in row) + " |" for row in cells)


#: "for the camping trip we need the tent and two sleeping bags, also the stove": what it is for, then what is listed.
_FOR = re.compile(r"^(?:ok(?:ay)? |so )*(?:for (?:the |my |our )?(?P<of>[\w' -]{3,40}?),? )?(?:we|i|you)(?:'ll| will)? (?:need|want|have|should|must)(?: to (?:get|buy|bring|pack|do|have))? (?P<rest>.+)$", re.I)
_NEXT = re.compile(r"\s*[,;.]\s*(?:and |but |then |also |plus )*(?:(?:don'?t|do not) forget (?:to (?:bring |get |buy |pack )?)?|remember (?:to )?|also |we (?:also )?need )?|\s+(?:and also|also|and then|plus)\s+", re.I)
_BUT = re.compile(r"\s+but (?=(?:we |i )?(?:have|haven't|need|don't)\b)", re.I)


def listed(text: str) -> str:
    """A sentence that lists things as one bullet each, "" when it is prose and lists nothing."""
    from tessellate.ai.composer_told import spelled

    found = _FOR.match(" ".join(spelled(text).split()))
    if not found or "\n" in text.strip():
        return ""
    parts = [p.strip(" .") for p in _NEXT.split(found["rest"]) if p.strip(" .")]
    items = [i for p in parts for i in ([_BUT.sub(", but ", p)] if _BUT.search(p) else re.split(r"\s+and\s+(?!\w+ (?:it|them)\b)", p))]
    if len(items) < 3:
        return ""
    items = [re.sub(r"^(?:the|a|an|some) ", "", item, flags=re.I) for item in items]
    return (f"**{_up(found['of'])}**\n\n" if found["of"] else "") + "\n".join(f"- {_up(item)}" for item in items)
