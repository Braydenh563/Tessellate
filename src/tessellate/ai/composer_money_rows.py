"""Money asked like a database (LEDGER L-chat-628): the rows `money_records`
reads, queried in the person's own words. "groceries by month", "budgets as
a table with month, groceries and eating out", "biggest expense in
November", "how much has my rent changed", "eating out in total, just the
number": a filter (what, which months, budgets only), an operation (list,
total, average, count, biggest, smallest, change over time), a grouping (by
month), an order, the columns named, and the shape (list, table, one
figure). Every figure is a row's or arithmetic over rows; nothing else is
said. The same reply is a model's facts (decision 75).

Answers only when the question names money (a category the notes hold, or a
money word) and asks a query shape; anything else goes on to the older
readers (`composer_money`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from tessellate.core.calendar_words import month_said
from tessellate.ai import composer_money_records as money_records, realise, recognise

_MONEY = re.compile(r"\b(?:expenses?|spen[dt]|spending|amounts?|costs?|cost|budgets?|money|paid|payments?|bills?|figures)\b|\bwent on\b|\bexpensive\b", re.I)
_CHANGE = re.compile(r"\b(?:chang\w*|gone (?:up|down)|go(?:ne)? (?:up|down)|went (?:up|down)|ris(?:e|en)|rose|increase\w*|decrease\w*|over time|history)\b|^what has my .+ been\b", re.I)
#: "When does the rent go up" asks a day, which the note says; the figures of the months only say what it was.
_STILL_TO_COME = re.compile(r"^(?:when|what (?:day|date)|how soon) (?:does|do|is|are|will|'?s)\b", re.I)
_AVERAGE = re.compile(r"\b(?:average|mean|typical(?:ly)?)\b", re.I)
#: "How many hours did I spend on the deck" counts time, not money (tests/test_composer_measures_1030.py).
_COUNT = re.compile(r"^(?:and )?how many\b(?! (?:hours?|hrs?|minutes?|mins?|days?|weeks?|years?|km|kilomet\w*|miles?|met(?:re|er)s?|steps?|kg|kilos?|calories)\b)", re.I)
#: "How much do I spend on rent" asks the rate a note states ("rent $1,200 a month", C30), not a sum; "did" and "have" sum.
_TOTAL = re.compile(r"\b(?:total|altogether|in all|sum|add(?:s)? up|come(?:s)? to)\b|^how much (?:did|have) (?:i|we) (?:spen[dt]|pa(?:id|y))\b|^how much went on\b", re.I)
_MOST = re.compile(r"\b(?:biggest|largest|highest|most expensive|priciest|cost(?:s|ed)? the most|top)\b", re.I)
_LEAST = re.compile(r"\b(?:smallest|cheapest|lowest|least expensive|cost(?:s|ed)? the least)\b", re.I)
#: "list my November amounts", "show every grocery amount", "all my expenses": a list asked of the rows (a "groceries list" is a note's, not this).
_LIST = re.compile(r"^(?:list|show(?: me)?|give me)\b|\b(?:every|all(?: of)? (?:my|the))\b.*\b(?:amounts?|expenses?|spending|costs?|figures|payments?)\b", re.I)
#: "By month", "each month": a listing; "rent a month" is a rate, not a listing (C30).
_BY_MONTH = re.compile(r"\b(?:by|each|every|per) month\b|\bmonthly\b|\bmonth[- ]by[- ]month\b", re.I)
_TABLE = re.compile(r"\b(?:table|tabulate|columns?|grid)\b", re.I)
_NUMBER_ONLY = re.compile(r"\b(?:just|only) (?:the )?(?:number|figure|total|amount|sum)\b|\b(?:number|figure) only\b", re.I)
_BUDGET = re.compile(r"\bbudgets?\b", re.I)
#: Orders, read and taken off before the operation is read ("biggest first" is an order, not a maximum).
_ORDERS = (
    (re.compile(r",?\s*\b(?:newest|latest|most recent) first\b|,?\s*\b(?:in )?reverse(?: order)?\b|\bdescending\b", re.I), ("month", True)),
    (re.compile(r",?\s*\b(?:oldest|earliest) first\b|\bchronological(?:ly)?\b|\bascending\b", re.I), ("month", False)),
    (re.compile(r",?\s*\b(?:biggest|largest|highest|most expensive) first\b|\b(?:largest|biggest) to smallest\b|\bmost to least\b|\bby (?:size|amount)\b", re.I), ("amount", True)),
    (re.compile(r",?\s*\b(?:smallest|cheapest|lowest) first\b|\bsmallest to (?:largest|biggest)\b|\bleast to most\b", re.I), ("amount", False)),
)
_COLUMN_WORDS = {"month": "month", "months": "month", "date": "month", "when": "month", "category": "category", "what": "category",
                 "item": "category", "thing": "category", "amount": "amount", "cost": "amount", "figure": "amount", "how much": "amount",
                 "note": "note", "source": "note", "where": "note"}
_COLUMNS_AFTER = re.compile(r"\b(?:with(?: the)?|columns?|showing|:)\s+(?P<cols>[a-z ,'&]+?)(?:\s+(?:from|in|for|by|per|as|newest|oldest|biggest|smallest)\b|[,.]?\s*$)", re.I)


@dataclass
class Ask:
    cats: list[str]
    first: date | None = None
    last: date | None = None
    budgets: bool = False
    op: str = "list"
    by_month: bool = False
    table: bool = False
    number: bool = False
    columns: list[str] = field(default_factory=list)
    order: tuple | None = None
    #: Notes that mention what was asked with a figure no row holds: the total is "at least" (L-chat-937).
    unplaced: list = field(default_factory=list)


def _stem(word: str) -> str:
    word = word.lower()
    return word[:-3] + "y" if word.endswith("ies") else word[:-1] if word.endswith("s") and not word.endswith("ss") else word


def _named(text: str, cats: list[str]) -> list[str]:
    """The categories the question names, in the order it names them ("grocery" is groceries)."""
    words = " ".join(_stem(w) for w in re.findall(r"[a-z']+", text.lower()))
    found = []
    for cat in cats:
        hit = re.search(rf"\b{re.escape(' '.join(_stem(w) for w in cat.split()))}\b", words)
        if hit:
            found.append((hit.start(), cat))
    return [cat for _at, cat in sorted(found)]


def _order(text: str) -> tuple[str, tuple | None]:
    for pattern, order in _ORDERS:
        if pattern.search(text):
            return pattern.sub(" ", text), order
    return text, None


def _window(text: str, now: datetime, rows: list) -> tuple[date | None, date | None]:
    """The months the question names, read by the recogniser; of two readings, the one the rows hold."""
    spans = [s.value for s in recognise.recognise(text, now=now) if s.kind == "range"]
    #: "biggest November expense": a month name said alone, read by the recogniser on its own.
    for word in [] if spans else [w for w in re.findall(r"[a-z]+", text.lower()) if w in recognise.MONTH_NAMES]:
        spans = [s.value for s in recognise.recognise(word, now=now) if s.kind == "range"]
        break
    if not spans:
        return None, None
    held = [s for s in spans if any(s[0] <= r.month <= s[1] for r in rows)]
    first, last, _size = (held or spans)[0]
    return first, last


def _op(text: str) -> str:
    for name, pattern in (("change", _CHANGE), ("average", _AVERAGE), ("count", _COUNT), ("most", _MOST), ("least", _LEAST), ("total", _TOTAL)):
        if pattern.search(text):
            return name
    return "list" if _LIST.search(text) or _TABLE.search(text) or _BY_MONTH.search(text) else ""


def _columns(text: str, cats: list[str]) -> list[str]:
    """The columns asked for, by name: month, category, amount, note, or a category as its own column."""
    hit = _COLUMNS_AFTER.search(text)
    if not hit:
        return []
    out: list[str] = []
    for part in re.split(r",|\band\b", hit.group("cols")):
        part = re.sub(r"\b(?:the|my)\b", " ", part).strip().lower()
        name = _COLUMN_WORDS.get(part) or next(iter(_named(part, cats)), "")
        if name and name not in out:
            out.append(name)
    return out


#: A total, a biggest and a smallest over priced sentences are the older reader's (`composer_money`: subjects, currencies, plans
#: and periods); over "Label number" lines, named by a category or a month, they are these rows'.
#: What `composer_money` answers over sentences: a total, a most, a least and a plain list ("list my expenses",
#: "show me my spending", tests/test_composer_owner_1030.py), each figure read in its sentence.
_SINGLE = frozenset({"total", "most", "least", "list"})


def _lines_only(rows: list, named: list[str], first: date | None, last: date | None) -> bool:
    if not (named or first):
        return False
    kept = [r for r in rows if (not named or r.category in named) and (not first or first.replace(day=1) <= r.month <= last)]
    #: One line among them is enough: the older reader would total the sentences and leave it out (L-chat-937).
    return bool(kept) and (any(r.line for r in kept) or all(r.kind in ("rate", "change") for r in kept))


def _claimed(text: str, op: str, order: tuple | None, rows: list, named: list, window: tuple) -> bool:
    """A total, a most, a least or a plain list over sentences is `composer_money`'s; these rows claim it only as lines."""
    return op not in _SINGLE or bool(order) or bool(_BY_MONTH.search(text) or _TABLE.search(text)) or _lines_only(rows, named, *window)


#: "What do I spend each month" asks for the standing amounts the notes give ("rent £950 a month"), which `composer_money` says.
EACH_TIME = re.compile(r"^(?:and |so )?(?:what|how much) do (?:i|we) (?:usually |normally )?(?:spend|pay)\b.*\b(?:a|per|each|every) (?:week|fortnight|month|year)$", re.I)


def _standing_asked(text: str, rows: list) -> bool:
    """Nothing to query: no rows, or a question on the standing amounts."""
    return not rows or bool(EACH_TIME.match(text)) and any(r.kind == "rate" for r in rows)


def read(question: str, rows: list, now: datetime) -> Ask | None:
    """The query a question asks of the money rows, or None when it is not one."""
    text = " ".join(question.split()).rstrip("?.! ")
    cats = sorted({r.category for r in rows})
    named = _named(text, cats)
    if not (named or _MONEY.search(text)) or _standing_asked(text, rows):
        return None
    text, order = _order(text)
    op = _op(text)
    if op == "change" and _STILL_TO_COME.match(text):
        return None
    if not op and not order:
        return None
    first, last = _window(text, now, rows)
    if not _claimed(text, op, order, rows, named, (first, last)):
        return None
    ask = Ask(named, first, last, bool(_BUDGET.search(text)), op or "list", bool(_BY_MONTH.search(text)), bool(_TABLE.search(text)),
              bool(_NUMBER_ONLY.search(text)), _columns(text, cats), order)
    if any(c in cats for c in ask.columns):
        ask.by_month, ask.cats = True, [c for c in ask.columns if c in cats]
    return ask


def _rows(rows: list, ask: Ask) -> list:
    """The records the filter keeps (`money_records.records`: each month, category and figure once)."""
    budgets = ask.budgets and any(r.kind == "budget" for r in rows)
    return [row for row in rows if not ((ask.cats and row.category not in ask.cats) or (budgets and row.kind != "budget")
                                        or (ask.first and row.month < ask.first.replace(day=1)) or (ask.last and row.month > ask.last))]


def _money(value: float, sign: str) -> str:
    return f"{sign}{value:,.0f}" if value == int(value) else f"{sign}{value:,.2f}"


def _month(day: date, today: date, full: bool = False) -> str:
    return f"{day:%B %Y}" if full else month_said(day, today)


def _link(row) -> str:  # noqa: ANN001
    return f"[**{row.note}**](#/notes/{row.note_id})" if row.note_id else f"**{row.note}**"


def _sorted(rows: list, ask: Ask, default=("month", False)) -> list:  # noqa: ANN001
    key, desc = ask.order or default
    return sorted(rows, key=(lambda r: r.amount) if key == "amount" else (lambda r: r.month), reverse=desc)


def _by_month(rows: list) -> dict:
    """{month: {category: amount}}, the figures of a month and category added up."""
    out: dict = {}
    for row in rows:
        cell = out.setdefault(row.month, {})
        cell[row.category] = cell.get(row.category, 0) + row.amount
    return out


def _what(ask: Ask, rows: list) -> str:
    cats = ask.cats or sorted({r.category for r in rows})
    return realise.join_items(cats) if len(cats) < 4 else "your amounts"


def _pivot(ask: Ask, rows: list, sign: str, today: date) -> tuple[list, list]:
    """A month a row, a category a column."""
    cats = ask.cats or sorted({r.category for r in rows})
    grid = _by_month(rows)
    months = sorted(grid, reverse=bool(ask.order and ask.order[1]))
    head = ["Month", *[c[:1].upper() + c[1:] for c in cats]]
    return head, [[_month(m, today, True), *[_money(grid[m][c], sign) if c in grid[m] else "" for c in cats]] for m in months]


def _flat(ask: Ask, rows: list, sign: str, today: date) -> tuple[list, list]:
    """A record a row, in the columns asked."""
    cols = ask.columns or ["month", "category", "amount"]
    cell = {"month": lambda r: _month(r.month, today, True), "category": lambda r: r.category, "amount": lambda r: _money(r.amount, sign), "note": _link}
    return [c[:1].upper() + c[1:] for c in cols], [[cell[c](r) for c in cols] for r in _sorted(rows, ask)]


def _table(ask: Ask, rows: list, sign: str, today: date) -> str:
    pivot = ask.by_month or any(c not in ("month", "category", "amount", "note") for c in ask.columns)
    head, body = (_pivot if pivot else _flat)(ask, rows, sign, today)
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(row) + " |" for row in body]
    return "\n".join(lines)


def _listed(ask: Ask, rows: list, sign: str, today: date) -> str:
    if ask.table:
        return _table(ask, rows, sign, today)
    one = len({r.category for r in rows}) == 1
    if ask.by_month:
        grid = _by_month(rows)
        months = sorted(grid, reverse=bool(ask.order and ask.order[1]))
        lead = f"{_what(ask, rows)[:1].upper()}{_what(ask, rows)[1:]} by month:"
        items = [f"- {_month(m, today)}: " + ", ".join((_money(v, sign) if one else f"{c} {_money(v, sign)}") for c, v in grid[m].items()) for m in months]
        return "\n".join([lead, "", *items])
    items = [f"- {_month(r.month, today)}: {'' if one else r.category + ', '}{_money(r.amount, sign)} ({_link(r)})" for r in _sorted(rows, ask)]
    return "\n".join(items)


def _extreme(ask: Ask, rows: list, sign: str, today: date) -> str:
    pick = (max if ask.op == "most" else min)(rows, key=lambda r: r.amount)
    if ask.number:
        return _money(pick.amount, sign)
    word = "biggest" if ask.op == "most" else "smallest"
    when = f" in {_month(ask.first, today)}" if ask.first and ask.last and (ask.last - ask.first).days < 32 else ""
    return f"Your {word} expense{when} was {pick.category}, {_money(pick.amount, sign)} ({_link(pick)})."


#: A total shows the rows it added, this many at most.
_ROWS_SHOWN = 20


def _summed(rows: list, sign: str, today: date, months: bool) -> list[str]:
    """The rows a total added, each with its note."""
    shown = [f"- {_money(r.amount, sign)}{' in ' + _month(r.month, today) if months else ''} ({_link(r)})" for r in rows[:_ROWS_SHOWN]]
    more = len(rows) - _ROWS_SHOWN
    return shown + ([f"- and {more} more"] if more > 0 else [])


def _unplaced(ask: Ask) -> list[str]:
    if not ask.unplaced:
        return []
    links = realise.join_items([f"[**{title}**](#/notes/{note_id})" for note_id, title in ask.unplaced[:5]])
    one = len(ask.unplaced) == 1
    return ["", f"{'One more note mentions' if one else 'More notes mention'} {_what(ask, [])} with a figure I could not place: {links}."]


def _sum(ask: Ask, rows: list, sign: str, today: date) -> str:
    total = sum(r.amount for r in rows)
    if ask.number:
        return _money(total, sign)
    what = _what(ask, rows)
    grid = _by_month(rows)
    least = "at least " if ask.unplaced else ""
    if len(grid) < 2:
        lead = f"{what[:1].upper()}{what[1:]} in {_month(next(iter(grid)), today)} comes to {least}{_money(total, sign)}:"
    else:
        parts = realise.join_items([f"{_money(sum(grid[m].values()), sign)} in {_month(m, today)}" for m in sorted(grid)])
        lead = f"{what[:1].upper()}{what[1:]} comes to {least}{_money(total, sign)} in total, {parts}:"
    return "\n".join([lead, "", *_summed(rows, sign, today, len(grid) > 1), *_unplaced(ask)])


def _average(ask: Ask, rows: list, sign: str, today: date) -> str:
    grid = _by_month(rows)
    mean = sum(sum(v.values()) for v in grid.values()) / len(grid)
    if ask.number:
        return _money(round(mean, 2), sign)
    what = _what(ask, rows)
    months = realise.join_items([_month(m, today) for m in sorted(grid)])
    return f"{what[:1].upper()}{what[1:]} averages {_money(round(mean, 2), sign)} a month over {realise.count_word(len(grid))} months ({months})."


def _count(ask: Ask, rows: list, sign: str, today: date) -> str:
    n = len(rows)
    if ask.number:
        return str(n)
    when = f" in {_month(ask.first, today)}" if ask.first and ask.last and (ask.last - ask.first).days < 32 else ""
    said = realise.join_items([f"{r.category} {_money(r.amount, sign)}" for r in _sorted(rows, ask)])
    word = realise.count_word(n)
    return f"{word[:1].upper()}{word[1:]} amount{'s' if n != 1 else ''}{when}: {said}."


def _single(cat: str, step: tuple, sign: str, today: date) -> str:
    """One figure only: a month still to come is when it falls due, not when it began (L-chat-1901)."""
    month, amount = step
    cat = re.sub(r"\s+(?:is|are)(?: now)?$", "", cat)  # "rota budget is now 1200" names the rota budget
    if month > today:
        return f"Your {cat} is {_money(amount, sign)}, due in {_month(month, today)}; nothing earlier to compare."
    return f"Your {cat} has stayed at {_money(amount, sign)} since {_month(month, today)}."


def _change(ask: Ask, rows: list, sign: str, today: date) -> str:
    lines = []
    for cat in ask.cats or sorted({r.category for r in rows}):
        steps: list = []
        for month, cell in sorted(_by_month([r for r in rows if r.category == cat]).items()):
            if not steps or steps[-1][1] != cell[cat]:
                steps.append((month, cell[cat]))
        moved = steps[-1][1] - steps[0][1]
        if ask.number:
            return _money(abs(moved), sign)
        path = " to ".join(f"{_money(v, sign)} ({_month(m, today)})" for m, v in steps)
        how = "no change" if not moved else f"{'up' if moved > 0 else 'down'} {_money(abs(moved), sign)}{' in all' if len(steps) > 2 else ''}"
        lines.append(f"Your {cat} went from {path}: {how}." if len(steps) > 1 else _single(cat, steps[0], sign, today))
    return "\n".join(lines)


_SAY = {"list": _listed, "most": _extreme, "least": _extreme, "total": _sum, "average": _average, "count": _count, "change": _change}


def say(ask: Ask, rows: list, today: date) -> str:
    """The query's answer, in the shape asked for, or the line that no amount matched."""
    kept = _rows(rows, ask)
    if not kept:
        what = realise.join_items(ask.cats) if ask.cats else "money"
        when = f" in {_month(ask.first, today)}" if ask.first else ""
        if ask.cats and rows:
            return f"Your notes hold amounts, but I could not tell which were {what}{when}."
        return f"I found no amounts for {what}{when}."
    sign = next((r.currency for r in kept if r.currency), "")
    if ask.table and ask.op in ("list", "total") or ask.by_month and ask.op == "list":
        return _listed(ask, kept, sign, today)
    return _SAY[ask.op](ask, kept, sign, today)


def _not_placed(ask: Ask, notes: list[dict], kept: list) -> list[tuple]:
    """(id, title) of each note in the months asked that names a category asked beside a figure, with no row of it read."""
    placed = {r.note_id for r in kept}
    out = []
    for note in notes:
        month = money_records._written(note).replace(day=1)  # noqa: SLF001
        if note.get("id") in placed or (ask.first and not ask.first.replace(day=1) <= month <= ask.last):
            continue
        for sentence in money_records._SPLIT.split(str(note.get("content") or "")):  # noqa: SLF001
            if _named(sentence, ask.cats) and re.search(r"\d", recognise.without_windows(sentence)):
                out.append((note.get("id"), money_records.title_of(note)))
                break
    return out


def answer(question: str, notes: list[dict], now: datetime, *, number: bool = False) -> str | None:
    """The money answer to `question`, or None; `number` when "just the number" was asked and taken off."""
    rows = money_records.records(notes)
    ask = read(question, rows, now)
    if ask and number:
        ask.number = True
    if ask and ask.op == "total" and ask.cats:
        ask.unplaced = _not_placed(ask, notes, _rows(rows, ask))
    return say(ask, rows, now.date()) if ask else None
