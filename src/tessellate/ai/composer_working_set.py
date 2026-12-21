"""Count, total, filter and sort the items the last answer listed (L-chat-738).

"total them" after the subscriptions repeated Netflix, "sort them by date" read
the Japan trip and "how many of them are over 10" searched for "10": the turn is
about what was just shown, so it is answered from those sentences before any
search. An item is a sentence of that answer that names a thing (`items_said`)."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_follow_rank, composer_newest, realise
from tessellate.core import clock

_LEAD = r"^(?:and |so |ok |okay |now |can you |could you |please )*"
_COUNT = re.compile(
    _LEAD + r"how many(?: (?P<noun>[a-z]{3,}))??(?: of (?:them|those|these))?(?: (?:are|is) (?:there|that))?(?: in total| altogether)?"
    r"(?: (?:are |were |is )?(?P<how>about|on|for|with|over|under|more than|less than|above|below|after|before) (?P<what>.+?))?[?.! ]*$",
    re.I,
)
_TOTAL = re.compile(_LEAD + r"(?:total (?:them|those|these|it) ?(?:up)?|add (?:them|those|these) up|what(?:'s| is) the total|sum (?:them|those|these)(?: up)?|how much (?:is that|are they) (?:in total|altogether|all together))[?.! ]*$", re.I)
_SORT = re.compile(_LEAD + r"(?:sort|order|put|list) (?:them|those|these)(?: in order)? (?:by (?:date|day|when)|oldest first|newest first|in date order|by newest|by oldest)[?.! ]*$", re.I)
_AMOUNT = re.compile(r"(?<![\w.])([£$€]?)(\d[\d,]*(?:\.\d+)?)(?: (a|per) (week|month|year|day|night|hour))?")
_LOW = {"under", "less than", "below", "before"}
#: "which was fastest": the least or most of what each listed item says, a time ("26:00") before an amount.
_MOST = re.compile(
    _LEAD + r"(?:which|what)(?: one)?(?: (?:was|is|were|are))?(?: the)? (?P<word>fastest|quickest|shortest|slowest|longest|cheapest|dearest|priciest|most expensive|biggest|largest|smallest|lowest|highest)(?: one)?[?.! ]*$",
    re.I,
)
_LEAST = {"fastest", "quickest", "shortest", "cheapest", "smallest", "lowest"}
_TIME = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])")


#: The lines of an answer that frame it, never one of its items.
_FRAME = re.compile(r"^(?:from your|i count|i found|also|here|by date|you have|your notes|there (?:is|are))\b", re.I)
_SOURCE = re.compile(r",? (?:from|as) your [^,.]+ note(?: has it)?$", re.I)


def _items(history: list[dict] | None) -> list[str]:
    """The item sentences of the newest of the last four answers that listed two or more: things it named,
    or lines that each say an amount or a date."""
    for turn in reversed((history or [])[-4:]):
        said = str(turn.get("answer") or "")
        #: A line ending in a colon leads the list in ("2 runs, oldest first:"); it is not one of its items.
        rows = [_SOURCE.sub("", s.rstrip(".")) for s in composer_newest.sentences(said) if not _FRAME.match(s) and len(s.split()) >= 3 and not s.rstrip().endswith(":")]
        listed = len(composer_follow_rank.items_said(said)) >= 2 or sum(bool(_AMOUNT.search(r)) for r in rows) >= 2
        if len(rows) >= 2 and listed:
            return rows
    return []


def _lower(row: str) -> str:
    return "you" + row[3:] if row.startswith("You ") else row


def _amount(sentence: str) -> tuple[float, str, str] | None:
    """The one amount a sentence says, with its currency and its rate ("a month"); None for none or several."""
    found = [m for m in _AMOUNT.finditer(sentence) if not re.match(r"\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", sentence[m.start():].lower())]
    if len(found) != 1:
        return None
    m = found[0]
    return float(m.group(2).replace(",", "")), m.group(1), f" {m.group(3)} {m.group(4)}" if m.group(4) else ""


def _figure(n: float) -> str:
    return f"{n:,.2f}" if n % 1 else f"{n:,.0f}"


def _kept(rows: list[str], how: str, what: str, today: date) -> list[str]:
    """The rows a filter keeps: about a word, or an amount or a date past a bound."""
    how = how.lower()
    if how in ("about", "on", "for", "with"):
        return [r for r in rows if re.search(rf"\b{re.escape(what.lower().rstrip('s'))}", r.lower())]
    bound = _amount(what)
    if bound is not None:
        low = how in _LOW
        return [r for r in rows if (got := _amount(r)) and (got[0] < bound[0] if low else got[0] > bound[0])]
    return []


def _measure(rows: list[str]) -> list[float] | None:
    """One figure per row: its time in seconds when every row says one, else its one amount."""
    times = [_TIME.findall(r) for r in rows]
    if all(len(t) == 1 for t in times):
        return [int(t[0][0]) * 60 + int(t[0][1]) for t in times]
    amounts = [_amount(r) for r in rows]
    return [a[0] for a in amounts] if all(amounts) else None


def _most(found: re.Match, rows: list[str]) -> str | None:
    figures = _measure(rows)
    if not figures or len(set(figures)) < 2:
        return None
    word = found.group("word").lower()
    pick = min(figures) if word in _LEAST else max(figures)
    best = [r for r, f in zip(rows, figures) if f == pick]
    if len(best) != 1:
        return None
    dated = re.match(r"(\d{1,2} [A-Z][a-z]+), (.+)$", best[0])
    return f"The {word} was on {dated.group(1)}: {dated.group(2)}." if dated else f"The {word} was {_lower(best[0])}."


def _count(found: re.Match, rows: list[str], today: date) -> str:
    kept = _kept(rows, found.group("how"), found.group("what"), today) if found.group("how") else rows
    if not kept:
        return f"None of the {realise.count_word(len(rows))} I listed."
    told = realise.join_items([_lower(r) for r in kept]) if found.group("how") else ""
    head = f"{realise.count_word(len(kept)).capitalize()} of the {realise.count_word(len(rows))} I listed"
    if told:
        return f"{head}: {told}."
    return f"{realise.count_word(len(rows)).capitalize()}, in what I listed."


def _total(rows: list[str]) -> str | None:
    amounts = [a for r in rows if (a := _amount(r))]
    rates = {a[2] for a in amounts}
    if len(amounts) < 2 or len(rates) > 1:
        return None
    total = sum(a[0] for a in amounts)
    sums = " + ".join(f"{a[1]}{_figure(a[0])}" for a in amounts)
    return f"{amounts[0][1]}{_figure(total)}{amounts[0][2]} in all: {sums}."


def _sorted(history: list[dict] | None, today: date) -> str | None:
    for turn in reversed((history or [])[-4:]):
        dated = composer_newest._dated(str(turn.get("answer") or ""), today)  # noqa: SLF001
        if len(dated) >= 2:
            return "By date, oldest first:" + "".join(f"\n- {_SOURCE.sub('', s)}" for _, s in sorted(dated, key=lambda p: p[0]))
    return None


def reply(question: str, history: list[dict] | None) -> str | None:
    """The count, total or order of the last answer's items, or None when the turn asks none of these."""
    q = " ".join(str(question or "").split())
    today = clock.today()
    if _SORT.match(q):
        return _sorted(history, today)
    count, total, most = _COUNT.match(q), _TOTAL.match(q), _MOST.match(q)
    if not (count or total or most) or not (rows := _items(history)):
        return None
    if most:
        return _most(most, rows)
    if count and count.group("noun") and not _names(count.group("noun"), history):
        return None
    return _count(count, rows, today) if count else _total(rows)


def _names(noun: str, history: list[dict] | None) -> bool:
    """Whether a recent answer's lead says the counted noun ("how many runs" after "2 runs, ...")."""
    leads = " ".join(str(t.get("answer") or "").split("\n", 1)[0] for t in (history or [])[-4:]).lower()
    return bool(re.search(rf"\b{re.escape(noun.lower().rstrip('s'))}", leads))
