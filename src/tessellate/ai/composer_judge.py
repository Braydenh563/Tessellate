"""Judgement asks the notes hold the data for (L-chat-943): "can I afford the corolla" is its price against a budget,
"is my golf getting better" is two scores of one measure, "who owes me money" is the lent and owed lines as a typed
relation. Pure text over the notes; each answer says its figures and cites the notes it took them from.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai.composer_study_base import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_AFFORD = lazy_compile(r"^(?:please\s+)?(?:can|could|will)\s+i\s+(?:really\s+)?afford\s+(?:the|a|an|my|that|this)?\s*([\w' -]{2,40}?)\W*$", re.I)
_TREND = lazy_compile(r"^(?:is|are|am)\s+(?:my|the)\s+([\w' -]{2,30}?)\s+(?:getting|going|looking|trending)\s+(?:any\s+)?(better|worse|faster|slower|higher|lower)\W*$|^(?:is|are)\s+(?:my|the)\s+([\w' -]{2,30}?)\s+(?:improving|worsening|declining)\W*$", re.I)
_OWED = lazy_compile(r"^(?:who\s+owes\s+me(?:\s+(?:money|anything|something))?|(?:does\s+)?anyone\s+owes?\s+me(?:\s+(?:money|anything))?|who\s+do\s+i\s+owe|do\s+i\s+owe\s+(?:anyone|anybody)(?:\s+(?:money|anything))?)\W*$", re.I)
_NUMBER = lazy_compile(r"\$?\s?\d[\d,]*(?:\.\d+)?")
_BUDGET_CAP = lazy_compile(r"\bbudget\b.*\b(?:at most|max(?:imum)?|limit|up to|no more than|cap|under)\b|\b(?:at most|max(?:imum)?|limit|up to|no more than|cap)\b.*\bbudget\b", re.I)
_SENTENCES = lazy_compile(r"(?<=[.!?])\s+|\n+")
_LENT = lazy_compile(r"\b(?:i\s+)?lent\s+([A-Z][a-z]+)\s+(\$?\d[\d,]*(?:\.\d+)?(?:\s+dollars)?)", re.I)
_OWES_ME = lazy_compile(r"\b([A-Z][a-z]+)\s+owes\s+me\s+(\$?\d[\d,]*(?:\.\d+)?(?:\s+dollars)?)")
_I_OWE = lazy_compile(r"\bi\s+owe\s+([A-Z][a-z]+)\s+(\$?\d[\d,]*(?:\.\d+)?(?:\s+dollars)?)", re.I)
_BORROWED = lazy_compile(r"\bborrowed\s+(\$?\d[\d,]*(?:\.\d+)?(?:\s+dollars)?)\s+from\s+([A-Z][a-z]+)", re.I)
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_DAY = lazy_compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:\s+(\d{4}))?\b", re.I)


def _lines(ctx: Ctx):  # noqa: ANN202
    for note in ctx.notes[:400]:
        for sentence in _SENTENCES.split(str(note.get("content") or "")):
            if sentence.strip():
                yield note, sentence.strip()


def _value(text: str) -> float:
    return float(re.sub(r"[^\d.]", "", text) or 0)


def _shown(value: float) -> str:
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"


def _link(note: dict) -> str:
    return f"[{note.get('title') or 'note'}](#/notes/{note['id']})"


def _first(ctx: Ctx, wanted) -> tuple[dict, str] | None:  # noqa: ANN001
    """The first line of the notes that `wanted` accepts."""
    return next(((n, s) for n, s in _lines(ctx) if wanted(s)), None)


def _afford(ctx: Ctx, thing: str) -> Reply | None:
    words = [w for w in re.findall(r"[a-z]+", thing.lower()) if len(w) > 2]
    price = _first(ctx, lambda s: bool(words) and all(w in s.lower() for w in words) and bool(_NUMBER.search(s)) and not _BUDGET_CAP.search(s))
    budget = _first(ctx, lambda s: bool(_BUDGET_CAP.search(s) and _NUMBER.search(s)))
    if price is None or budget is None:
        return None
    cost, cap = _value(_NUMBER.findall(price[1])[0]), _value(_NUMBER.findall(budget[1])[0])
    name = thing.strip()[:1].upper() + thing.strip()[1:]
    side = "under" if cost <= cap else "over"
    lead = f"{'Yes' if cost <= cap else 'No'}. {name} is {_shown(cost)}, {_shown(abs(cap - cost))} {side} your budget of {_shown(cap)}."
    return Reply(f"{lead} ({_link(price[0])}, {_link(budget[0])})", cites=[{"note_id": n["id"], "sentence": s} for n, s in (price, budget)])


def _scored(ctx: Ctx, subject: str) -> list[tuple[date, float, dict, str]]:
    words = [w for w in re.findall(r"[a-z]+", subject.lower()) if len(w) > 2]
    out = []
    for note, sentence in _lines(ctx):
        day, number = _DAY.search(sentence), _NUMBER.search(_DAY.sub(" ", sentence))
        if words and number and day and all(w in sentence.lower() or w in str(note.get("title") or "").lower() for w in words):
            year = int(day.group(3)) if day.group(3) else ctx.now.year
            out.append((date(year, _MONTHS[day.group(2).lower()[:3]], int(day.group(1))), _value(number.group(0)), note, sentence))
    return sorted(out, key=lambda row: row[0])


def _trend(ctx: Ctx, subject: str) -> Reply | None:
    rows = _scored(ctx, subject)
    if len(rows) < 2 or rows[0][1] == rows[-1][1]:
        return None
    (d1, v1, n1, s1), (d2, v2, n2, s2) = rows[0], rows[-1]
    way = "up" if v2 > v1 else "down"
    text = f"Your {subject} went {way} from {_shown(v1)} on {d1.day} {d1:%B} to {_shown(v2)} on {d2.day} {d2:%B}, {_shown(abs(v2 - v1))} {'higher' if v2 > v1 else 'lower'}. Whether that is better depends on the measure; your notes do not say. ({_link(n1)}" + (f", {_link(n2)})" if n2["id"] != n1["id"] else ")")
    return Reply(text, cites=[{"note_id": n1["id"], "sentence": s1}, {"note_id": n2["id"], "sentence": s2}])


def _owed(ctx: Ctx) -> Reply | None:
    lines: list[str] = []
    cites: list[dict] = []
    for note, sentence in _lines(ctx):
        for pattern, who, amount, mine in ((_LENT, 1, 2, False), (_OWES_ME, 1, 2, False), (_I_OWE, 1, 2, True), (_BORROWED, 2, 1, True)):
            found = pattern.search(sentence)
            if found:
                line = f"You owe {found.group(who)} {found.group(amount)}" if mine else f"{found.group(who)} owes you {found.group(amount)}"
                lines.append(f"- {line} ({_link(note)})")
                cites.append({"note_id": note["id"], "sentence": sentence})
    return Reply("\n".join(lines), cites=cites) if lines else None


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.asked or ctx.question or "").split())
    if found := _AFFORD.match(text):
        return _afford(ctx, found.group(1))
    if found := _TREND.match(text):
        return _trend(ctx, found.group(1) or found.group(3))
    return _owed(ctx) if _OWED.match(text) else None
