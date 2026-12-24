"""A table in the last answer is a working set with columns (L-chat-1905, decision 75: model on and off read the same rows).

Each row keeps its kind and id (read off the `#/docs/4` or `#/notes/9` link in its first cell) and every number
column it has, so "which is the longest", "how many words in total", "only the documents" and "what is the
average" run over the rows, where the line reader in `composer_working_set` only sees sentences."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from tessellate.ai.composer_study_base import Reply
from tessellate.core import request_words

_KINDS = {"docs": "document", "notes": "note"}
_LINK = re.compile(r"\[([^\]]+)\]\(#/(docs|notes)/(\d+)\)")
_NUM = re.compile(r"([$£€])?\s?(\d[\d,]*(?:\.\d+)?)\s*([a-z%]*)", re.I)
_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}")
_HIGH = "longest|biggest|largest|highest|most|greatest|heaviest|costliest|priciest|biggest"
_LOW = "shortest|smallest|lowest|fewest|least|cheapest|lightest"
_NOUN = r"(?:one|document|note|file|item|row)s?"
_BEST = re.compile(rf"{request_words.SET_LEAD}(?:which|what)(?: {_NOUN})?(?: (?:is|has|have|was|are))?(?: the)? (?P<w>{_HIGH}|{_LOW})(?: (?P<c>[a-z]+?))?(?: {_NOUN})?\W*$", re.I)
_TOTAL = re.compile(rf"{request_words.SET_LEAD}(?:how (?:many|much) (?P<c>[a-z]+) (?:in total|altogether|all together|in all)|(?:what(?:'s| is) )?the (?P<k>total|sum|average|mean)(?: (?:number of|of))?(?: (?P<d>[a-z]+))?|(?P<k2>total|sum|add up|average)(?: up)?(?: the)?(?: (?P<d2>[a-z]+))?)\W*$", re.I)
_ONLY = re.compile(rf"{request_words.SET_LEAD}(?:(?:show|list|keep|give me|filter to)(?: me)? )?(?:only|just) (?:the )?(?P<k>documents?|notes?)(?: ones?)?\W*$", re.I)
_HOW_MANY_KIND = re.compile(rf"{request_words.SET_LEAD}how many (?:of (?:them|those|these) )?(?:are |is )?(?:(?:the )?(?P<k>documents?|notes?))\W*$", re.I)
_SKIP = {"them", "those", "these", "it", "up", "number", "total", "of", "the"}


@dataclass
class Row:
    cells: list[str]
    label: str
    link: str = ""
    kind: str = ""
    nums: dict[int, tuple[float, str, str]] = field(default_factory=dict)  # column -> (value, shown, unit)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _number(cell: str) -> tuple[float, str, str] | None:
    found = _NUM.search(re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cell))
    if not found or not re.fullmatch(r"\s*(?:about |roughly )?" + re.escape(found.group(0).strip()) + r"\s*", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cell)):
        return None
    return float(found[2].replace(",", "")), found.group(0).strip(), (found[3] or "").lower().rstrip("s") if not found[1] else found[1]


def _row(line: str) -> Row:
    cells = _cells(line)
    link = _LINK.search(cells[0]) if cells else None
    row = Row(cells, _LINK.sub(r"\1", cells[0]) if cells else "", link.group(0) if link else "", _KINDS[link[2]] if link else "")
    for i, cell in enumerate(cells[1:], 1):
        if (got := _number(cell)) is not None:
            row.nums[i] = got
    return row


def table(answer: str) -> tuple[list[str], list[Row]]:
    """The header cells and data rows of the first markdown table in the answer; none when it has no table."""
    lines = [ln for ln in (answer or "").splitlines() if ln.strip().startswith("|")]
    if len(lines) < 4 or not _SEPARATOR.match(lines[1].strip()):
        return [], []
    return _cells(lines[0]), [_row(ln) for ln in lines[2:]]


def _column(head: list[str], rows: list[Row], word: str) -> int | None:
    """The number column the ask names ("words"), else the first one every row fills."""
    full = [i for i in range(1, len(head)) if all(i in r.nums for r in rows)]
    if word and word not in _SKIP:
        for i in full:
            if word[:4] in head[i].lower() or any(word[:4] in r.nums[i][2] for r in rows):
                return i
        return None
    return full[0] if full else None


def _unit(rows: list[Row], col: int) -> str:
    units = {r.nums[col][2] for r in rows}
    return units.pop() if len(units) == 1 and not units <= {""} else ""


def _show(value: float, shown: str, unit: str) -> str:
    return shown if shown else f"{value:,.2f}".replace(".00", "") + (f" {unit}" if unit else "")


def _name(row: Row) -> str:
    return row.link or row.label


def _best(head: list[str], rows: list[Row], found: re.Match) -> Reply | None:
    price = "cost" if found["w"].lower() in {"cheapest", "costliest", "priciest"} else ""
    col = _column(head, rows, (found["c"] or price).lower())
    if col is None or len(rows) < 2:
        return None
    high = found["w"].lower() in _HIGH.split("|")
    ranked = sorted(rows, key=lambda r: r.nums[col][0], reverse=high)
    top, next_up = ranked[0], ranked[1]
    if top.nums[col][0] == next_up.nums[col][0]:
        return Reply(f"{_name(top)} and {_name(next_up)} tie at {top.nums[col][1]} for {found['w'].lower()}.")
    word = found["w"].lower()
    verb = f"has the {word}{' ' + (found['c'] or '').lower() if found['c'] else ''}" if word in {"most", "fewest", "least"} else f"is the {word}"
    return Reply(f"{_name(top)} {verb}, {top.nums[col][1]}. Next is {_name(next_up)}, {next_up.nums[col][1]}.")


def _sum(head: list[str], rows: list[Row], found: re.Match) -> Reply | None:
    word = (found["c"] or found["d"] or found["d2"] or "").lower()
    col = _column(head, rows, word)
    kind = (found["k"] or found["k2"] or "total").lower()
    if col is None:
        return None
    values = [r.nums[col][0] for r in rows]
    first = rows[0].nums[col]
    symbol = first[2] if first[2] in {"$", "£", "€"} else ""
    unit = "" if symbol else _unit(rows, col)
    unit = unit + ("s" if unit and sum(values) != 1 else "")
    if kind in {"average", "mean"}:
        return Reply(f"The average is {symbol}{sum(values) / len(values):,.1f}{' ' + unit if unit else ''} across {len(values)} rows.".replace(".0 ", " ").replace(".0 across", " across"))
    return Reply(f"{len(values)} rows add up to {symbol}{sum(values):,.2f}{' ' + unit if unit else ''}.".replace(".00", ""))


def _kind_of(word: str) -> str:
    return "document" if word.lower().startswith("doc") else "note"


def _only(head: list[str], rows: list[Row], found: re.Match) -> Reply | None:
    kind = _kind_of(found["k"])
    kept = [r for r in rows if r.kind == kind]
    if not kept or len(kept) == len(rows):
        return None
    lines = [f"{len(kept)} of the {len(rows)} rows are {kind}s.", "", "| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    return Reply("\n".join(lines + ["| " + " | ".join(r.cells) + " |" for r in kept]))


def _count_kind(rows: list[Row], found: re.Match) -> Reply | None:
    kind = _kind_of(found["k"])
    if not any(r.kind for r in rows):
        return None
    hits = [r for r in rows if r.kind == kind]
    return Reply(f"{len(hits)} of the {len(rows)} rows {'is a' if len(hits) == 1 else 'are'} {kind}{'' if len(hits) == 1 else 's'}.")


def latest(history: list[dict] | None, last: str = "") -> str:
    """The newest answer that held a table: a one-line pick from it ("X is the longest") leaves the table the set."""
    for said in [last, *(str(t.get("answer") or "") for t in reversed(history or []))]:
        if len(table(said)[1]) >= 2:
            return said
    return ""


def answer(said: str, asked: str) -> Reply | None:
    """The reply to a question about the table in `said`, or None when there is no table or the ask is not one."""
    head, rows = table(said)
    if len(rows) < 2:
        return None
    if found := _BEST.match(asked):
        return _best(head, rows, found)
    if found := _TOTAL.match(asked):
        return _sum(head, rows, found)
    if found := _ONLY.match(asked):
        return _only(head, rows, found)
    if found := _HOW_MANY_KIND.match(asked):
        return _count_kind(rows, found)
    return None
