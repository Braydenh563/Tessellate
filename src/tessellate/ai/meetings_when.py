"""Meetings in a named time, by the day each one is (L-chat-9200).

"How many meetings did I have this month" was counted as notes written this month, and "when is my next meeting
tomorrow" was read by nobody. The date phrase is found by the app's own reader and cut out; what is left is the question.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import meetings_ask, realise, recognise_windows
from tessellate.entry import meeting_people, people
from tessellate.entry.meeting_people import Meeting

LISTED = 10

_WHO = r"(?: with (?P<{}>[^\W\d_][\w'’ -]*?))?"
_PAST = r"(?:did (?:i|we)(?: (?:have|attend|go to))?|have (?:i|we) (?:had|attended|been (?:to|in))|(?:i|we) (?:had|attended)|were there)"
_VERB = rf"(?: (?P<verb>{_PAST}|(?:do|will) (?:i|we)(?: (?:have|got|be having))?|(?:am|are) (?:i|we) having|have (?:i|we)(?: got)?|are there))?"
_COUNT = re.compile(meetings_ask._LEAD + "how many meetings" + _WHO.format("who") + _VERB + _WHO.format("then") + r"(?: so far)?\W*$", re.I)
_LIST = re.compile(meetings_ask._LEAD + rf"(?:what|which) meetings (?P<verb>{_PAST})" + _WHO.format("who") + r"\W*$", re.I)


def _cut(text: str, today: date) -> tuple[str, str, tuple[date, date] | None] | None:
    """The sentence without its date phrase, the phrase, and its days; None for two phrases."""
    found = recognise_windows.find(text)
    if len(found) > 1:
        return None
    if not found:
        return text, "", None
    start, end, phrase = found[0]
    tense = "past" if re.search(r"\b(?:did|had|was|were|last)\b", text, re.I) else "future"
    days = recognise_windows.span(phrase, today, tense)
    if days is None:
        return None
    return " ".join(f"{text[:start]} {text[end:]}".split()), phrase, days[:2]


def _with(session: Session, who: str, meetings: list[Meeting]) -> tuple[str, list[Meeting]]:
    if not who:
        return "", meetings
    called, mine = meetings_ask._of(people.known(session), who, meetings)
    return (f" with {called}", mine) if mine else ("", [])


def _rows(meetings: list[Meeting]) -> str:
    lines = [f"- {meetings_ask.said(m.title, m.id, m.at)}" for m in meetings[:LISTED]]
    if len(meetings) > LISTED:
        lines.append(f"- And {len(meetings) - LISTED} more.")
    return "\n".join(lines)


def _meant(verb: str, past: bool, days: tuple[date, date] | None, meetings: list[Meeting], now: datetime) -> list[Meeting]:
    """Those in the named days, only the held after "did", only the coming after "do" or "will"."""
    inside = [m for m in meetings if not days or days[0] <= m.starts.date() <= days[1]]
    if past:
        return [m for m in inside if m.ends < now]
    if verb.lower().startswith(("do ", "will ", "am ", "are i", "are we")):
        return [m for m in inside if m.ends >= now]
    return inside


def _counted(verb: str, phrase: str, days: tuple[date, date] | None, who: str, meetings: list[Meeting], now: datetime) -> str:
    """How many there are of the ones the verb means (held, ahead, or all), and which."""
    past = bool(re.fullmatch(_PAST, verb, re.I))
    held = sorted(_meant(verb, past, days, meetings, now), key=lambda m: m.starts, reverse=past)
    when = f" {phrase}" if phrase else ""
    if past and days and days[0] <= now.date() < days[1]:
        when += " so far"
    if not held:
        return f"No meeting{who} is written for {phrase.removeprefix('on ')}." if phrase else f"No meeting{who} is written yet."
    had = ("had" if phrase else "have had") if past else "have"
    head = f"You {had} {len(held)} {'meeting' if len(held) == 1 else 'meetings'}{who}{when}"
    return f"{head}:\n\n{_rows(held)}"


def _nearest(session: Session, asked: str, phrase: str, days: tuple[date, date], meetings: list[Meeting], now: datetime, coming: bool) -> str | None:
    """The next, or last, meeting inside the named time, with who was asked for."""
    called, mine = _with(session, asked, meetings)
    if not mine:
        return None
    side = [m for m in mine if (m.ends >= now) == coming]
    inside = [m for m in side if days[0] <= m.starts.date() <= days[1]]
    pick = min if coming else max
    word = "next" if coming else "last"
    if inside:
        one = pick(inside, key=lambda m: m.starts)
        return f"Your {word} meeting{called} {'is' if coming else 'was'} {meetings_ask._meeting(one)}{_others(session, asked, one)}."
    nothing = f"No meeting{called} is written for {phrase.removeprefix('on ')}."
    if not side:
        return nothing
    one = pick(side, key=lambda m: m.starts)
    return f"{nothing} The {word} one {'is' if coming else 'was'} {meetings_ask._meeting(one)}{_others(session, asked, one)}."


def _others(session: Session, asked: str, meeting: Meeting) -> str:
    directory = people.known(session)
    others = [a for a in meeting.attendees if not asked or not meetings_ask._is_them(directory, asked, a)]
    return f", with {realise.join_items(others)}" if others else ""


def _how_many(session: Session, groups: dict, phrase: str, days: tuple[date, date] | None, meetings: list[Meeting], now: datetime) -> str | None:
    who = groups.get("who") or groups.get("then") or ""
    called, mine = _with(session, who, meetings)
    if who and not mine:
        return None
    return _counted(groups.get("verb") or "", phrase, days, called, mine, now)


def answer(session: Session, text: str) -> str | None:
    """What a sentence asks of the meetings in a named time, or None."""
    if "meet" not in text.lower():
        return None
    now = meeting_people.now()
    cut = _cut(text, now.date())
    if cut is None:
        return None
    rest, phrase, days = cut
    meetings = meeting_people.every(session)
    if not meetings:
        return None
    if match := _COUNT.match(rest) or (days and _LIST.match(rest)):
        return _how_many(session, match.groupdict(), phrase, days, meetings, now)
    for ways, coming in ((meetings_ask._NEXT_ASKED, True), (meetings_ask._LAST_ASKED, False)):
        if days and (match := next((m for way in ways if (m := way.match(rest))), None)):
            return _nearest(session, meetings_ask._named(match), phrase, days, meetings, now, coming)
    return None
