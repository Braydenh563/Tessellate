"""Meetings, asked for in Ask and Chat, with no model.

"When am I next meeting Priya?", "when did I last meet Tomas?", "who was in the budget meeting?" have one right answer,
the date and the names the meeting's note holds. Searched for, they found a note naming Priya and quoted its first action
item. A question about somebody in no meeting, or a name no meeting has, is left to the notes' own readers.

With a model up the same words are handed to it as facts (`parity_reads.answer`, which is how both paths reach this).
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.core.listing import listed
from tessellate.core import clock, config, deps
from tessellate.entry import meeting_people, people, task_lines
from tessellate.entry import meetings as shape
from tessellate.entry.manager_text import wiki_plain
from tessellate.entry.meeting_people import Meeting
from tessellate.repo import reminders as reminder_repo

#: How many decisions, and how many open items, the last meeting is said with.
SHOWN = 3

_LEAD = r"^(?:(?:please|hey|ok|okay|so|and|then|also|can you tell me|tell me)[, ]+)*"
_WITH = r"(?: with (?P<who>[^\W\d_][\w'’ -]*?))"
_MET = r"(?P<met>[^\W\d_][\w'’ -]*?)"
_IS = r"(?:when(?:'s|’s| is| was)|what(?:'s|’s| is| was))"
_NEXT = (
    rf"{_IS} (?:my |the |our )?next meeting{_WITH}?",
    rf"when (?:am i|are we) next meeting (?:with |up with )?{_MET}",
    rf"when (?:do|will) (?:i|we) next meet (?:with |up with )?{_MET}",
    rf"when (?:do|will) (?:i|we) meet (?:with |up with )?{_MET} next",
    rf"when (?:am i|are we) meeting (?:with |up with )?{_MET}(?: next)?",
)
_LAST = (
    rf"{_IS} (?:my |the |our )?(?:last|latest|most recent) meeting{_WITH}?",
    rf"when did (?:i|we) last (?:meet|have a meeting) (?:with |up with )?{_MET}",
    rf"when did (?:i|we) meet (?:with |up with )?{_MET} last",
)
_WHO = (
    r"who (?:was|were|is|are|will be|came|went|attended|attends)(?: (?:in|at|to|coming|going|invited)){0,2} "
    r"(?:the |my |our )?(?P<title>.+?)"
)
_ONE = rf"(?:(?:my |the |our )?last meeting{_WITH}?|(?:the |my |our )?(?P<title>.+?))"
_DECIDED = (rf"what (?:did (?:we|i) (?:decide|agree)|(?:was|were|got) (?:decided|agreed))(?: on)? (?:in|at|during) {_ONE}",)
_OPEN = (
    rf"what(?:'s|’s| is| was| are)? (?:still |left )?(?:open|outstanding|to do|to be done) (?:from|in|after|since) {_ONE}",
    rf"what (?:are|were) (?:my |the |our )?(?:open )?(?:action items|actions|next steps|tasks) (?:from|of|in|after) {_ONE}",
)


def _asked(ways: tuple[str, ...]) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(_LEAD + way + r"\W*$", re.I) for way in ways)


_NEXT_ASKED, _LAST_ASKED, _WHO_ASKED = _asked(_NEXT), _asked(_LAST), _asked((_WHO,))
_DECIDED_ASKED, _OPEN_ASKED = _asked(_DECIDED), _asked(_OPEN)
#: Asked about what is still ahead, not what was.
_COMING = re.compile(r"\bwho (?:is|are|will)\b", re.I)
_MEET = re.compile(r"\bmeet(?:ing|ings|up)?\b", re.I)


def _named(match: re.Match) -> str:
    return next((g.strip() for g in match.groupdict().values() if g), "")


def _when(at: datetime, timed: bool) -> str:
    return realise.say_day(at.date(), meeting_people.now().date()) + (f" at {at:%H:%M}" if timed else "")


def said(title: str, note: int, at: str) -> str:
    """A meeting by its link and its day: "[Harbour sync](#/notes/3), Monday 28 December at 14:00"."""
    return f"[{title}](#/notes/{note}), {_when(shape.starts(at), ':' in at)}"


def when(meeting: Meeting) -> str:
    return _when(meeting.starts, ":" in meeting.at)


def _meeting(meeting: Meeting) -> str:
    return said(meeting.title, meeting.id, meeting.at)


def _is_them(directory: people.Directory, asked: str, attendee: str) -> bool:
    """Whether an attendee is who was asked for: the same contact, or, for somebody with no page, the same name."""
    person, there = directory.named(asked), directory.named(attendee)
    if person is not None or there is not None:
        return person == there
    said, name = asked.casefold(), attendee.strip().casefold()
    return said == name or said == name.split(" ")[0]


def _of(directory: people.Directory, asked: str, meetings: list[Meeting]) -> tuple[str, list[Meeting]]:
    """What to call who was asked for, and the meetings they are in."""
    mine = [m for m in meetings if any(_is_them(directory, asked, a) for a in m.attendees)]
    called = {a.strip() for m in mine for a in m.attendees if _is_them(directory, asked, a)}
    person = directory.named(asked)
    if person is None and len({c.casefold() for c in called if " " in c}) > 1:
        return "", []
    return max(called, key=lambda c: (len(c), c), default=asked) if person is None else person.name, mine


def _first(name: str) -> str:
    return name.strip().casefold().split(" ")[0]


def _whose(directory: people.Directory, found: dict, first: str, attendee: str) -> tuple | None:
    """Which of the people of that first name an attendee is, as (key, the name to say); None for somebody else."""
    person, written = directory.named(attendee), attendee.strip()
    if person is not None:
        return (person, person.name) if person in found or _first(written) == first else None
    return (written.casefold(), written) if " " in written and _first(written) == first else None


def _several(directory: people.Directory, asked: str, meetings: list[Meeting]) -> tuple[list[tuple[str, list[Meeting]]], list[Meeting]]:
    """Each person a bare first name could be, with their meetings, and the meetings that write only that name.
    Nothing when one person can be meant."""
    first = asked.strip().casefold()
    if not first or " " in first or directory.named(asked) is not None:
        return [], []
    found: dict = {person: (person.name, []) for person in directory.all_named(asked)}
    bare: list[Meeting] = []
    for meeting in meetings:
        for attendee in meeting.attendees:
            whose = _whose(directory, found, first, attendee)
            if whose is None:
                if attendee.strip().casefold() == first and directory.named(attendee) is None:
                    bare.append(meeting)
                continue
            mine = found.setdefault(whose[0], (whose[1], []))[1]
            if meeting not in mine:
                mine.append(meeting)
    return (sorted(found.values(), key=lambda row: row[0].casefold()), bare) if len(found) > 1 else ([], [])


def _could_be(asked: str, rows: list, lines: list[str]) -> str:
    names = [called for called, _ in rows]
    return f"“{asked}” could be {listed(names, 'or')}.\n\n" + "\n".join(lines)


def _next_of(rows: list[Meeting], now: datetime) -> Meeting | None:
    return min((m for m in rows if m.ends >= now), key=lambda m: m.starts, default=None)


def _last_of(rows: list[Meeting], now: datetime) -> Meeting | None:
    return max((m for m in rows if m.ends < now), key=lambda m: m.starts, default=None)


def _next_each(session: Session, directory: people.Directory, asked: str, rows: list, bare: list[Meeting]) -> str:
    now, lines, coming = meeting_people.now(), [], []
    for called, met in rows:
        ahead, last = _next_of(met, now), _last_of(met, now)
        if ahead:
            coming.append(ahead.starts)
            lines.append(f"- {called}: {_meeting(ahead)}.")
        else:
            lines.append(f"- {called}: no meeting note is still to come.{f' The last was {_meeting(last)}.' if last else ''}")
    if ahead := _next_of(bare, now):
        coming.append(ahead.starts)
        lines.append(f"- {asked}, surname not written: {_meeting(ahead)}.")
    return _reminded(session, directory, asked, min(coming, default=None)) + _could_be(asked, rows, lines)


def _last_each(asked: str, rows: list, bare: list[Meeting]) -> str:
    now = meeting_people.now()
    lines = [f"- {called}: {_meeting(last) + '.' if (last := _last_of(met, now)) else 'no meeting note yet.'}" for called, met in rows]
    if last := _last_of(bare, now):
        lines.append(f"- {asked}, surname not written: {_meeting(last)}.")
    return _could_be(asked, rows, lines)


def _reminded(session: Session, directory: people.Directory, asked: str, until: datetime | None) -> str:
    """An open reminder to meet them before `until`: a meeting with no note of its own."""
    zone = config.user_now(deps.get_config()).tzinfo
    now = meeting_people.now()
    for reminder in sorted(reminder_repo.every(session), key=lambda r: clock.naive_utc(r.due_at)):
        due = clock.aware_utc(reminder.due_at).astimezone(zone).replace(tzinfo=None)
        text = wiki_plain(reminder.text or "")
        if due < now or (until is not None and due >= until) or not _MEET.search(text):
            continue
        note = reminder_repo.its_note(session, reminder)
        if note is not None and note.is_private:
            continue
        if asked and not _says(directory, asked, text):
            continue
        return f"You have a reminder first: “{text}”, {_when(due, True)}.\n\n"
    return ""


def _says(directory: people.Directory, asked: str, text: str) -> bool:
    person = directory.named(asked)
    names = [asked, *((person.name, person.name.split(" ")[0]) if person else ())]
    return any(re.search(rf"\b{re.escape(name)}\b", text, re.I) for name in names)


def _decided(meeting: Meeting) -> list[str]:
    return [f"- Decided: {wiki_plain(d)}" for d in shape.section_items(meeting.content, shape.DECISIONS)]


def _open(meeting: Meeting) -> list[str]:
    return [f"- Still open: {task_lines.said(a['text'])}" for a in shape.action_items(meeting.content) if not a["done"]]


def _left(meeting: Meeting) -> str:
    """What it decided and what is still open, a line each."""
    lines = [*_decided(meeting)[:SHOWN], *_open(meeting)[:SHOWN]]
    return "\n\n" + "\n".join(lines) if lines else ""


def ahead(session: Session, *, title: str = "", who: str = "") -> Meeting | None:
    """The next meeting of that name, with that person, or of all."""
    if title:
        return next(iter(titled(session, title)[0]), None)
    meetings, now = meeting_people.every(session), meeting_people.now()
    if who:
        directory = people.known(session)
        rows, bare = _several(directory, who, meetings)
        meetings = [m for _, met in rows for m in met] + bare if rows else _of(directory, who, meetings)[1]
    return _next_of(meetings, now)


def _next(session: Session, asked: str) -> str | None:
    directory, now = people.known(session), meeting_people.now()
    rows, bare = _several(directory, asked, meeting_people.every(session))
    if rows:
        return _next_each(session, directory, asked, rows, bare)
    called, meetings = _of(directory, asked, meeting_people.every(session)) if asked else ("", meeting_people.every(session))
    if not meetings:
        return None
    having = f" with {called}" if called else ""
    ahead = min((m for m in meetings if m.ends >= now), key=lambda m: m.starts, default=None)
    sooner = _reminded(session, directory, asked, ahead and ahead.starts)
    if ahead is None:
        last = max(meetings, key=lambda m: m.starts)
        return f"{sooner}No meeting note{having} is still to come. The last one was {_meeting(last)}."
    others = [a for a in ahead.attendees if not asked or not _is_them(directory, asked, a)]
    return f"{sooner}Your next meeting{having} is {_meeting(ahead)}{', with ' + realise.join_items(others) if others else ''}."


def _last_held(session: Session, asked: str) -> tuple[str, Meeting | None]:
    """What to call who was asked for, and the last meeting held, with them when somebody was."""
    now, meetings, called = meeting_people.now(), meeting_people.every(session), ""
    if asked:
        called, meetings = _of(people.known(session), asked, meetings)
    return called, max((m for m in meetings if m.ends < now), key=lambda m: m.starts, default=None)


def _last(session: Session, asked: str) -> str | None:
    rows, bare = _several(people.known(session), asked, meeting_people.every(session))
    if rows:
        return _last_each(asked, rows, bare)
    called, last = _last_held(session, asked)
    return last and f"Your last meeting{' with ' + called if called else ''} was {_meeting(last)}.{_left(last)}"


def titled(session: Session, title: str) -> tuple[list[Meeting], list[Meeting]]:
    """The meetings of a name: those to come, soonest first, and those held, the last one first."""
    wanted = title.strip().casefold()
    names = {wanted, re.sub(r"\s+meeting$", "", wanted)}
    same, now = [m for m in meeting_people.every(session) if m.title.casefold() in names], meeting_people.now()
    ahead = sorted((m for m in same if m.ends >= now), key=lambda m: m.starts)
    return ahead, sorted((m for m in same if m.ends < now), key=lambda m: m.starts, reverse=True)


def _who_was(session: Session, title: str, coming: bool) -> str | None:
    """Who a meeting of that name lists: the next one when what is ahead is asked about, else the last one held."""
    one = next((m for m in titled(session, title)[0 if coming else 1] if m.attendees), None)
    if one is None:
        return None
    many = len(one.attendees) > 1
    verb = ("are" if many else "is") + " down for" if coming else ("were" if many else "was") + " in"
    return f"{realise.join_items(list(one.attendees))} {verb} {_meeting(one)}."


def about_a_meeting(sentence: str) -> bool:
    return bool(_MEET.search(sentence))


def _said_of(meeting: Meeting, lines, none: str) -> str:  # noqa: ANN001
    rows = lines(meeting)
    return f"In {_meeting(meeting)}:\n\n" + "\n".join(rows) if rows else f"{none} in {_meeting(meeting)}."


def _of_one(session: Session, match: re.Match, lines, none: str) -> str | None:  # noqa: ANN001
    """What one meeting decided or left open, whole; `none` when it says nothing of it."""
    if title := match.group("title"):
        meeting = next(iter(titled(session, title)[1]), None)
    else:
        who = match.group("who") or ""
        rows, _ = _several(people.known(session), who, meeting_people.every(session))
        if rows:
            now = meeting_people.now()
            held = [(called, _last_of(met, now)) for called, met in rows]
            said = [f"**{called}**\n\n{_said_of(m, lines, none)}" for called, m in held if m]
            return "\n\n".join(said) or None
        meeting = _last_held(session, who)[1]
    return None if meeting is None else _said_of(meeting, lines, none)


def answer(session: Session, question: str) -> str | None:
    """The meeting a sentence asks for, in words, or None when it asks for none."""
    text = " ".join((question or "").split())
    readers = (
        (_NEXT_ASKED, lambda m: _next(session, _named(m))),
        (_LAST_ASKED, lambda m: _last(session, _named(m))),
        (_DECIDED_ASKED, lambda m: _of_one(session, m, _decided, "No decision is written")),
        (_OPEN_ASKED, lambda m: _of_one(session, m, _open, "Nothing is still open")),
        (_WHO_ASKED, lambda m: _who_was(session, m.group("title"), bool(_COMING.search(text)))),
    )
    for ways, reader in readers:
        if match := next((m for way in ways if (m := way.match(text))), None):
            return reader(match)
    return None
