"""A figure a note gives, worked on by what the question adds to it (L-chat-8402).

"How much is the hotel for 4 nights" was told the price of one; "it should be 1.2, mine shows 0.6, is that bad" was told
only the 1.2; "after rent, food and savings how much do I need a month" was shown two notes about a month. The note's own
figure is found by the words asked about, the sum is done, and the sentence is quoted so it can be checked.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, realise

_UNIT = r"nights?|days?|weeks?|months?|hours?|people|persons?|lessons?|sessions?|tickets?|kids|children|adults"
_FOR_SO_MANY = re.compile(rf"^(?:and |so |ok )?(?:how much|what)\b(?P<about>.+?)\b(?:for|over)\s+(?:the |all )?(?P<n>\d{{1,3}}|two|three|four|five|six|seven|eight|nine|ten)\s+(?P<unit>{_UNIT})\b[?.!\s]*$", re.I)
_NUMBER = {w: n for n, w in enumerate("two three four five six seven eight nine ten".split(), 2)}
_ONE_EACH = re.compile(r"(?P<sign>[£$€])\s?(?P<price>\d[\d,]*(?:\.\d+)?)\s*(?:/|(?:a|an|per|each|every)\s+)(?P<unit>[a-z]+)\b", re.I)
_SAME_UNIT = {"people": "person", "persons": "person", "kids": "child", "children": "child"}
_NOT_ABOUT = frozenset({"cost", "price", "pay", "much", "come", "total", "will", "be"})

_FIGURE = r"\d+(?:[.,]\d+)?"
_MINE_NOW = re.compile(rf"\b(?:mine'?s?|it'?s|it is|this is|now|shows?|showing|reading|reads|says?|currently|sitting|sits|down to|up to|got) (?:\w+ ){{0,2}}?(?P<now>{_FIGURE})", re.I)
_ASKS_LEVEL = re.compile(r"\b(?:supposed to|should|meant to|normal|too (?:low|high|much)|is that (?:bad|ok|okay|right|fine|low|high|normal|enough))\b", re.I)
_SET_LEVEL = re.compile(rf"\b(?:should|supposed to|meant to|must|keep|aim|normal|ideal|target|recommended)\b[^.\d]*?(?P<level>{_FIGURE})\s*(?P<unit>[a-z%°]+)?", re.I)

_NEED = re.compile(r"\bhow much (?:money )?(?:do|will|would|should|must) (?:i|we) (?:need|have) (?:to (?:earn|make|bring in|have|get) |coming in |a |per |each |every )", re.I)
_LABELLED = re.compile(r"(?P<label>[a-z][a-z' -]{1,24}?):?\s+(?P<sign>[£$€])\s?(?P<n>\d[\d,]*(?:\.\d+)?)", re.I)


def _money(sign: str, value: float) -> str:
    return f"{sign}{value:,.0f}" if value == int(value) else f"{sign}{value:,.2f}"


def _value(text: str) -> float:
    return float(text.replace(",", ""))


def _quote(note_id: int, content: str, sentence: str) -> str:
    return f"{ask_focus.quoted(sentence)}, {ask_focus._cited(note_id, content)}."  # noqa: SLF001


def _about(words: ask_claim.Words, said: str) -> tuple[str, ...]:
    return tuple(w for w in words(said) if w not in _NOT_ABOUT and not w.isdigit())


def _holding(session: Session, words: ask_claim.Words, about: tuple[str, ...], pattern: re.Pattern):  # noqa: ANN202
    """(the match, note id, content, sentence) for every sentence `pattern` reads whose note says all that was asked about."""
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        for sentence in sentences:
            if (found := pattern.search(sentence)) and about and all(ask_claim.same(w, {*words(sentence), *title}) for w in about):
                yield found, note_id, content, sentence


def _so_many(session: Session, question: str, words: ask_claim.Words) -> tuple[str, int, str] | None:
    asked = _FOR_SO_MANY.match(question)
    if not asked:
        return None
    unit = _SAME_UNIT.get(asked["unit"].lower(), asked["unit"].lower().rstrip("s"))
    about, count = _about(words, asked["about"]), int(_NUMBER.get(asked["n"].lower(), 0) or asked["n"])
    fits = [f for f in _holding(session, words, about, _ONE_EACH) if _SAME_UNIT.get(f[0]["unit"].lower(), f[0]["unit"].lower()) == unit]
    if len(fits) != 1:
        return None
    found, note_id, content, sentence = fits[0]
    price = _value(found["price"])
    return (f"{_money(found['sign'], price * count)}: {count} {asked['unit'].lower()} at {_money(found['sign'], price)} a {unit}. {_quote(note_id, content, sentence)}", note_id, " ".join(about))


def _against(session: Session, question: str, words: ask_claim.Words) -> tuple[str, int, str] | None:
    now = _MINE_NOW.search(question)
    if not now or not _ASKS_LEVEL.search(question):
        return None
    about = _about(words, _ASKS_LEVEL.sub(" ", question[: now.start()]))
    best = next(_holding(session, words, about, _SET_LEVEL), None)
    if best is None:
        return None
    found, note_id, content, sentence = best
    level, mine = _value(found["level"]), _value(now["now"])
    if not level:
        return None
    unit = f" {found['unit']}" if found["unit"] and found["unit"].lower() not in ("and", "or", "in", "on", "at", "for", "to", "when", "but") else ""
    part = mine / level
    if abs(part - 1) < 0.05:
        verdict = f"Yours at {now['now']} is right where it should be."
    else:
        size = "half of that" if 0.45 <= part <= 0.55 else f"{abs(part - 1):.0%} {'under' if part < 1 else 'over'}"
        verdict = f"Yours at {now['now']} is {size}, so yes, it's too {'low: bring it up' if part < 1 else 'high: bring it down'} to {found['level']}."
    return f"{found['level']}{unit}. {verdict} {_quote(note_id, content, sentence)}", note_id, " ".join(about)


def _asked_rows(rows: list[tuple], question: str, held: set[str], words: ask_claim.Words) -> list[tuple]:
    """The amounts the question names, two or more, and what is put by when it asks after saving."""
    named = [r for r in rows if set(words(r[0])) & held]
    if len(named) < 2:
        return []
    saving = [r for r in rows if r not in named and re.search(r"\bsav", r[0], re.I)] if re.search(r"\bsav", question, re.I) else []
    return [(re.sub(r"^.*\bsav\w*$", "savings", label, flags=re.I).lower(), sign, n) for label, sign, n in [*named, *saving]]


def _needed(session: Session, question: str, words: ask_claim.Words) -> tuple[str, int, str] | None:
    if not (_NEED.search(question) and re.search(r"\bmonth\b", question, re.I)):
        return None
    held = set(words(question))
    for note_id, content, _title, sentences in ask_claim.notes(session, words):
        line = next((s for s in sentences if len(_LABELLED.findall(s)) > 1 and re.search(r"\bmonth(?:ly)?\b", content, re.I)), None)
        if line is None:
            continue
        parts = _asked_rows([(m["label"].strip(), m["sign"], _value(m["n"])) for s in sentences for m in _LABELLED.finditer(s)], question, held, words)
        if not parts:
            continue
        total = sum(n for _, _, n in parts)
        return f"{_money(parts[0][1], total)} a month: {realise.join_items([f'{label} {_money(sign, n)}' for label, sign, n in parts])}. {_quote(note_id, content, line)}", note_id, "budget"
    return None


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:
    """(the answer, the note it quotes, what was asked about) when a note's figure and the question's make the answer."""
    asked = " ".join((question or "").split())
    return _so_many(session, asked, words) or _against(session, asked, words) or _needed(session, asked, words)
