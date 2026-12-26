"""Two money-module answers kept out of composer_money, which sits at its line cap: how far a savings goal is
from what the notes say is saved, and whether the latest run was faster (L-chat-1659). Imports no composer
module that imports composer_money, so there is no cycle."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_lists, recognise
from tessellate.core.lazyre import lazy_compile

_SAVINGS_ASK = lazy_compile(r"^(?:and )?how (?:far|close|near|much(?: more| further| left| short)?)\b(?=[^\d]*$)(?=.*\b(?:goal|target|aim)s?\b).*\b(?:savings?|money|funds?|debts?|deposit|mortgage|loan)\b", re.I)
PACE_ASK = lazy_compile(r"^(?:and )?(?:did|have) (?:i|we) (?P<verb>[a-z]+) (?P<cmp>faster|quicker|slower)\b", re.I)
_DAY_OF = lazy_compile(r"\bon (?P<d>\d{1,2})(?:st|nd|rd|th)? (?P<m>[A-Za-z]{3,9})\b", re.I)
_GOAL_WORD = lazy_compile(r"\b(?:goal|target|aim)s?\b", re.I)
_BARE_FIGURE = lazy_compile(r"(?<![\w.,])(?P<sign>[$£€¥]?)(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{3,}(?:\.\d+)?)(?![\w,]|\.\d)", re.I)
_MONTH_BEFORE = lazy_compile(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+$", re.I)
SAVED_WORD = lazy_compile(r"\b(?:saved|savings|balance|banked|put away|put aside|so far)\b", re.I)


def figures(text: str) -> list[tuple[str, float]]:
    """The amounts in a sentence that writes a sum without a currency sign ("6,200 in savings"); a year after a month is no amount."""
    found = []
    for m in _BARE_FIGURE.finditer(text):
        value = float(m["n"].replace(",", ""))
        if not (_MONTH_BEFORE.search(text[:m.start()]) and 1900 <= value <= 2100):
            found.append((m["sign"], value))
    return found


def holds_savings(text: str) -> bool:
    """A sentence with a saved or goal word and a bare sum."""
    return bool((SAVED_WORD.search(text) or _GOAL_WORD.search(text)) and figures(text))


def asked(q: str) -> str | None:
    """"savings" for "how far am I from my savings goal" (money, though "far" is a length word), "pace" for "did I run faster", else None."""
    return "savings" if _SAVINGS_ASK.match(q) else "pace" if PACE_ASK.match(q) else None


def answer(out, q: str, views: list, today: date, base: dict, say, forms) -> bool:  # noqa: ANN001
    """The savings-goal or pace answer an ask names; False for any other ask."""
    kind = asked(q)
    if kind == "savings":
        return saved_toward(out, views)
    if kind != "pace":
        return False
    m = PACE_ASK.match(q)
    verb = base.get(m["verb"].lower(), m["verb"].lower())
    return faster(out, verb, m["cmp"].lower(), forms(verb), views, today, say)


def _sum_said(sign: str, value: float) -> str:
    return f"{sign}{value:,.0f}" if value == int(value) else f"{sign}{value:,.2f}"


def _cite_all(out, line: str, *pairs) -> None:  # noqa: ANN001
    out.lines.append(line)
    for view, sentence in pairs:
        composer_lists._cite(out, view, sentence, line)  # noqa: SLF001


def _verdict(sign: str, aim: float, have: float) -> str:
    left = aim - have
    if left > 0:
        return f"You are {_sum_said(sign, left)} short of your {_sum_said(sign, aim)} savings goal, with {_sum_said(sign, have)} saved."
    if left < 0:
        return f"You have reached your {_sum_said(sign, aim)} savings goal, by {_sum_said(sign, -left)}."
    return f"You have just reached your {_sum_said(sign, aim)} savings goal."


def _goal_of(views: list):  # noqa: ANN202
    """The newest sentence that names a goal and holds a sum: (view, sentence, figures), or None."""
    goals = [(v, s, f) for v in views for s in v.sentences if _GOAL_WORD.search(s.text) and (f := figures(s.text))]
    return max(goals, key=lambda g: (g[0].written or date.min, -g[0].rank)) if goals else None


def _saved_in(views: list, view, sentence):  # noqa: ANN001, ANN202
    """The sentence saying what is saved, from the goal's own note first: (view, sentence, figures), or None."""
    held = [(v, s, f) for v in views for s in v.sentences if s is not sentence and not _GOAL_WORD.search(s.text) and SAVED_WORD.search(s.text) and (f := figures(s.text))]
    return min([h for h in held if h[0] is view] or held, key=lambda h: h[0].rank) if held else None


def saved_toward(out, views: list) -> bool:  # noqa: ANN001
    """"How far am I from my savings goal": the goal's figure less what the notes say is saved, both cited."""
    if not (goal := _goal_of(views)):
        out.lines.append("I found no savings goal figure in your notes.")
        return True
    view, sentence, figs = goal
    sign, aim = figs[0]
    if not (have := _saved_in(views, view, sentence)):
        _cite_all(out, f"Your savings goal is {_sum_said(sign, aim)}, but no note says how much you have saved.", (view, sentence))
        return True
    pairs = [have[:2]] + ([(view, sentence)] if sentence is not have[1] else [])
    _cite_all(out, _verdict(sign or have[2][0][0], aim, have[2][0][1]), *pairs)
    return True


def _run_of(view, sentence, forms: frozenset, today: date):  # noqa: ANN001
    """(day, seconds per metre, view, sentence, metres, seconds) when the sentence says the doing, a length, a time and its own day."""
    day = _DAY_OF.search(sentence.text)
    if not day or not set(re.findall(r"[a-z]+", sentence.text.lower())) & forms:
        return None
    month = recognise._MONTHS.get(day["m"].lower()) or recognise._MONTHS.get(day["m"].lower()[:3])  # noqa: SLF001
    measures = recognise.measures(sentence.text)
    length = next((m for m in measures if m[0] == "length"), None)
    clock = next((m for m in measures if m[0] == "time"), None)
    if not (length and clock and month and length[1] > 0):
        return None
    try:
        when = date(today.year if date(today.year, month, int(day["d"])) <= today else today.year - 1, month, int(day["d"]))
    except ValueError:
        return None
    return (when, clock[1] / length[1], view, sentence, length[1], clock[1])


def faster(out, verb: str, cmp: str, forms: frozenset, views: list, today: date, say) -> bool:  # noqa: ANN001
    """"Did I run faster": the newest two runs that say a length, a time and a day, by their pace."""
    runs = sorted((r for v in views for s in v.sentences if (r := _run_of(v, s, forms, today))), key=lambda r: r[0])
    if len(runs) < 2:
        return False
    (_d0, p0, v0, s0, _m0, t0), (_d1, p1, v1, s1, m1, t1) = runs[-2], runs[-1]
    quicker = p1 < p0
    wanted = quicker if cmp in ("faster", "quicker") else not quicker and p1 != p0
    now = f"{say('minutes', t1)} for {say('km', m1)} on {_DAY_OF.search(s1.text)[0][3:]}"
    before = f"{say('minutes', t0)} on {_DAY_OF.search(s0.text)[0][3:]}"
    line = (f"Same pace: {now}, and {before}." if p1 == p0 else f"{'Yes' if wanted else 'No'}, your latest {verb} was {'faster' if quicker else 'slower'}: {now}, against {before}.")
    _cite_all(out, line, (v1, s1), (v0, s0))
    return True
