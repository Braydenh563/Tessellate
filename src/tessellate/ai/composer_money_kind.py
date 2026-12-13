"""Money said by its kind (L-chat-498): spent, budgeted and planned are three
kinds and an answer names which. A budget line ("Rent: 1,520" in a note
titled or tagged budget) never answers "how much did I spend"; a cost is the
sum of a note's amounts; "left after rent" is income less the lines named.
Asks this module does not hold fall through to `composer_money`."""

from __future__ import annotations

import re
from datetime import date
from typing import NamedTuple

from tessellate.ai import composer_lists, composer_money
from tessellate.core.lazyre import lazy_compile

_SPEND_ON = lazy_compile(r"^how much (?:money )?(?:did|have|do) (?:i|we) (?:spend|spent|pay|paid) (?:on|for) (?P<x>[\w' -]+)$", re.I)
_COST = lazy_compile(r"^how much (?:did|does|do) (?:the |my |our )?(?P<x>[\w' -]+?) cost(?: me| us)?(?: in total| altogether)?$", re.I)
_PLAN = lazy_compile(r"^how much (?:do|did|will) (?:i|we) (?:plan|want|mean|intend|aim) to spend on (?P<x>[\w' -]+)$", re.I)
_IS = lazy_compile(r"^(?:how much|what) is (?:my|our|the) (?P<x>[\w' -]+?)(?: budget)?$", re.I)
_LEFT = lazy_compile(r"^how much (?:money )?(?:do|will|would) (?:i|we) have left(?: over)? after (?P<x>[\w' ,-]+)$", re.I)
#: A follow-on arrives with its subject put back ("how much more is my rent").
_MORE = lazy_compile(r"^(?:and )?how much more (?:is|was|would be) (?:that|it|this|(?:my|our|the) (?P<x>[\w' -]+))$", re.I)
_MORE_SAID = lazy_compile(r"[$£€¥]\s?\d[\d,]*(?:\.\d+)?\s+(?:more|less|extra|higher|lower|cheaper|dearer) than [^.,;]+", re.I)
_BUDGET = lazy_compile(r"\bbudget\w*\b", re.I)
_LINE = lazy_compile(r"^\s*[-*]?\s*(?P<label>[A-Za-z][\w' ]{0,40}?)\s*:\s*(?P<sign>[$£€¥]?)\s*(?P<n>\d[\d,]*(?:\.\d+)?)\b")
_AMOUNT = lazy_compile(r"(?P<sign>[$£€¥])\s?(?P<n>\d[\d,]*(?:\.\d+)?)")
_INCOME = lazy_compile(r"^(?:income|salary|wages?|pay|take[- ]home|earnings)$", re.I)
_A_MONTH = lazy_compile(r"\b(?:a|per|each) month\b|\bmonthly\b", re.I)
_STOP = frozenset("the my our a an on in of for to total altogether".split())


class _Line(NamedTuple):
    label: str
    symbol: str
    value: float
    view: object
    sentence: object


def _stem(word: str) -> str:
    word = word.lower().strip("'")
    for end, keep in (("ies", ""), ("es", "e"), ("s", ""), ("y", "")):
        if word.endswith(end) and len(word) > len(end) + 2:
            return word[: -len(end)] + keep
    return word


def _stems(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[\w']+", text) if w.lower() not in _STOP}


def _names(stems: set[str], text: str) -> bool:
    """Every asked stem starts a word of `text`: "book" names "Bookshop receipt"."""
    words = _stems(text)
    return all(any(w.startswith(s) for w in words) for s in stems)


def _budget(view) -> bool:  # noqa: ANN001
    tags = " ".join(map(str, view.note.get("tags") or []))
    return bool(_BUDGET.search(f"{view.title} {tags}"))


def _sign_of(view) -> str:  # noqa: ANN001
    m = _AMOUNT.search(str(view.note.get("content") or ""))
    return m.group("sign") if m else "$"


def _lines(views: list) -> list[_Line]:
    """Every "Label: figure" line of the budget notes."""
    return [
        _Line(m.group("label").strip(), m.group("sign") or _sign_of(view), float(m.group("n").replace(",", "")), view, sentence)
        for view in views if _budget(view)
        for sentence in view.sentences if (m := _LINE.match(sentence.text))
    ]


def _named(lines: list[_Line], stems: set[str]) -> list[_Line]:
    return [ln for ln in lines if stems and stems <= _stems(ln.label)]


def _spent(views: list, stems: set[str], today: date) -> list[_Line]:
    """Amounts paid in the notes about the subject (title or sentence), budget
    notes, prices ahead and standing amounts left out."""
    out = []
    for view in (v for v in views if not _budget(v)):
        titled = _names(stems, view.title)
        if composer_money._planned(view, today):  # noqa: SLF001
            continue
        for sentence in view.sentences:
            if not (titled or _names(stems, sentence.text)) or composer_money._RATE.search(sentence.text) or composer_money._PLANNED.search(sentence.text):  # noqa: SLF001
                continue
            out.extend(_Line(_label(sentence.text, m), m.group("sign"), float(m.group("n").replace(",", "")), view, sentence) for m in _AMOUNT.finditer(sentence.text))
    return out


def _label(text: str, m: re.Match) -> str:
    before = text[: m.start()].strip(" :-–,")
    return before.lower() if before and len(before.split()) <= 3 else ""


def _say(out, line: str, items: list) -> None:  # noqa: ANN001
    out.lines.append(line)
    for item in {id(i.sentence): i for i in items}.values():
        composer_lists._cite(out, item.view, item.sentence, line)  # noqa: SLF001


def _money(items: list) -> str:
    return composer_money._money(items[0].symbol, sum(i.value for i in items))  # noqa: SLF001


def _spent_line(items: list[_Line], said: str, cost: bool) -> str:
    total, names = _money(items), list(dict.fromkeys(i.view.title for i in items))
    lead = f"The {said} cost {total}" if cost else f"You spent {total} on {said}"
    if len(names) > 1:
        return f"{lead}, going by {composer_money._listed(names)}."  # noqa: SLF001
    parts = [f"{i.label} {composer_money._money(i.symbol, i.value)}" for i in items if i.label]  # noqa: SLF001
    tail = f": {composer_money._listed(parts)}" if len(items) > 1 and len(parts) == len(items) else ""  # noqa: SLF001
    return f"{lead}, going by {names[0]}{tail}."


def _budget_line(lines: list[_Line], said: str) -> str:
    return f"Your {lines[0].view.title} sets aside {_money(lines)} for {said}; that is budgeted, not spent."


def _spend(out, said: str, views: list, today: date, cost: bool) -> bool:  # noqa: ANN001
    stems = _stems(said)
    spent, budgeted = _spent(views, stems, today), _named(_lines(views), stems)
    by_title = spent and all(not _names(stems, i.sentence.text) for i in spent)
    if not spent or not (budgeted or cost or by_title) or len({i.symbol for i in spent}) > 1:
        return False
    _say(out, _spent_line(spent, said, cost), spent)
    if budgeted:
        _say(out, _budget_line(budgeted, said), budgeted)
    return True


def _plan(out, said: str, views: list, today: date) -> bool:  # noqa: ANN001
    stems = _stems(said)
    if not (budgeted := _named(_lines(views), stems)):
        return False
    _say(out, _budget_line(budgeted, said), budgeted)
    if spent := _spent(views, stems, today):
        _say(out, _spent_line(spent, said, False), spent)
    return True


def _is(out, said: str, views: list) -> bool:  # noqa: ANN001
    """"How much is my rent": the budget line, said as budgeted, and any other
    note's amount for it, said as planned when it is ahead."""
    stems = _stems(said)
    if not (budgeted := _named(_lines(views), stems)):
        return False
    _say(out, f"Your {budgeted[0].view.title} puts {said} at {_money(budgeted)}; that is budgeted.", budgeted)
    for view in (v for v in views if not _budget(v)):
        for sentence in (s for s in view.sentences if stems <= _stems(s.text) and _AMOUNT.search(s.text)):
            kind = "planned" if composer_money._PLANNED.search(sentence.text) or re.search(r"\bfrom\b|\bgoes up\b|\bwill\b", sentence.text, re.I) else "noted"  # noqa: SLF001
            _say(out, f"{view.title} gives a {kind} figure: {sentence.text.strip()}", [_Line("", "", 0, view, sentence)])
    return True


def _left(out, said: str, views: list) -> bool:  # noqa: ANN001
    """Income less the budget lines named: "left after rent"."""
    lines = _lines(views)
    income = [ln for ln in lines if _INCOME.match(ln.label)]
    parts = [_named(lines, _stems(p)) for p in re.split(r",\s*|\s+and\s+", said) if p.strip()]
    if not income or not parts or not all(parts) or len({i.symbol for i in income + sum(parts, [])}) > 1:
        return False
    less = [p[0] for p in parts]
    left = income[0].value - sum(p.value for p in less)
    sign = income[0].symbol
    month = " a month" if _A_MONTH.search(income[0].sentence.text) else ""
    named = composer_money._listed([f"{p.label.lower()} {composer_money._money(sign, p.value)}" for p in less])  # noqa: SLF001
    line = f"Going by your {income[0].view.title}, income of {composer_money._money(sign, income[0].value)}{month} less {named} leaves {composer_money._money(sign, left)}. These are budgeted figures, not spending."  # noqa: SLF001
    _say(out, line, [income[0], *less])
    return True


def _more(out, said: str | None, views: list) -> bool:  # noqa: ANN001
    """"How much more is that": the difference a note itself states."""
    stems = _stems(said or "")
    for view in views:
        for sentence in (s for s in view.sentences if stems <= _stems(s.text)):
            if m := _MORE_SAID.search(sentence.text):
                _say(out, f"That is {m.group(0).strip()}, going by {view.title}.", [_Line("", "", 0, view, sentence)])
                return True
    return False


def holds(question: str, text: str) -> bool:
    """A note whose title names what a cost or spend ask is about, with an
    amount: "Japan trip" for "how much did I spend on the trip", though no
    line of it says "spent"."""
    q = " ".join(composer_lists._q(question).split())  # noqa: SLF001
    m = _SPEND_ON.match(q) or _COST.match(q)
    title = text.strip().split("\n", 1)[0].lstrip("# ")
    return bool(m and _AMOUNT.search(text) and _stems(m.group("x")) <= _stems(title))


def answer(out, question: str, views: list, today: date) -> bool:  # noqa: ANN001
    """A money ask whose kind matters, said with its kind; False otherwise."""
    q = " ".join(composer_lists._q(question).split())  # noqa: SLF001
    if m := _SPEND_ON.match(q):
        return _spend(out, m.group("x"), views, today, False)
    if m := _COST.match(q):
        return _spend(out, m.group("x"), views, today, True)
    if m := _PLAN.match(q):
        return _plan(out, m.group("x"), views, today)
    if m := _LEFT.match(q):
        return _left(out, m.group("x"), views)
    if m := _MORE.match(q):
        return _more(out, m.group("x"), views)
    if m := _IS.match(q):
        return _is(out, m.group("x"), views)
    return False
