"""What the notes know of the person a gift or a birthday is being planned for (L-chat-8402).

"Ideas for mum's birthday" gave six gifts for anybody's mum while a note said "She likes orchids" and the day. What a
note says that person likes comes first, then how long there is, then the ideas."""

from __future__ import annotations

import re
from datetime import date

from sqlalchemy.orm import Session

from tessellate.ai import ask_focus
from tessellate.repo import chat_pool as chat_pool_repo

_PLANNED = re.compile(
    r"\b(?:ideas?|gifts?|presents?|get|buy|do|plan)\b.*?\bfor (?:my |our )?(?P<who>(?!(?:her|his|their|the|a|an)\b)[a-z]+?)(?:'?s)?(?: \d+(?:st|nd|rd|th))?(?: (?:birthday|bday|christmas|xmas|present|gift))?(?: (?:this|next) \w+)?[ .?!]*$"
    r"|\b(?:get|buy) (?:my |our )?(?P<them>[a-z]+) for (?:her|his|their|the|\w+)? ?(?:birthday|bday|christmas|xmas)\b", re.I)
#: "..., and how long have I got": answered by the day itself, which the note gives.
_TAIL = re.compile(r"[,;]? (?:and|plus|also) (?:how long|when|what day|how many)\b.*$", re.I)
_LIKES = re.compile(r"\b(?:likes|loves|enjoys|collects|wants|wanted|is into|favou?rite|has always|mentioned|hates|allergic)\b", re.I)
_BIRTHDAY = re.compile(r"\bbirthday\b", re.I)


def planned_for(question: str) -> str:
    """"mum" for "ideas for mums birthday", "" when nobody is named."""
    found = _PLANNED.search(_TAIL.sub("", question.replace("’", "'")))
    return (found["who"] or found["them"] or "").lower() if found else ""


def _on_them(line: str, before: list[str], named: re.Pattern) -> bool:
    """The line names them, or says "she" after one that did."""
    return bool(named.search(line)) or bool(re.match(r"(?:she|he|they)\b", line, re.I)) and any(named.search(b) for b in before)


def _liked(told: list[str], title: str, named: re.Pattern) -> list[str]:
    return [s for i, s in enumerate(told) if _LIKES.search(s) and _on_them(s, [*told[:i], title], named)]


def _how_far_off(day: date | None, today: date) -> list[str]:
    if day is None or day < today:
        return []
    away = (day - today).days
    when = "today" if not away else "tomorrow" if away == 1 else f"{away} days away"
    return [f"The birthday is {day.day} {day:%B}, {when}"]


def known(session: Session, question: str, today: date, day_named) -> str:  # noqa: ANN001
    """The lines that go before the ideas: what they like and how far off the day is, each from the note that says so.
    `day_named`: the composer's reader of a day written out, handed in by the chat route (tests/test_composer_boundary.py)."""
    who = planned_for(question)
    if len(who) < 3:
        return ""
    named = re.compile(rf"\b{re.escape(who)}(?:'?s)?\b", re.I)
    for row in chat_pool_repo.containing_text(session, who, 30):
        text = (row.content or "").replace("’", "'")
        told = ask_focus._sentences(text) if named.search(text) else []  # noqa: SLF001
        liked = _liked(told, text.split("\n")[0], named)
        born = next((s for s in told if named.search(s) and _BIRTHDAY.search(s)), "")
        day = day_named(born, today) if born else None
        if not (liked or day):
            continue
        parts = ([f"Start from this: {ask_focus.quoted(liked[0])}"] if liked else []) + _how_far_off(day, today)
        return f"{'. '.join(parts)}, {ask_focus._cited(row.id, row.content)}.\n\n" if parts else ""  # noqa: SLF001
    return ""
