"""What a meeting came to, and who was met in a stretch of days, asked for in Ask and Chat, with no model.

"Summarise the harbour sync" had answered "Here are your 3 matching notes: - [ ].": the form's own empty rows. A name no
meeting has is left to the notes' readers, and so is "tell me about" one word, which may be a subject as well."""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.ai import when as when_words
from tessellate.entry import meeting_people, people, task_lines
from tessellate.entry import meetings as shape
from tessellate.entry.manager_text import wiki_plain
from tessellate.entry.meeting_people import Meeting

#: Lines of each part, and people of a stretch of days: a glance, and the note has the rest.
SHOWN, PEOPLE_SHOWN = 6, 12
#: "lately" and "recently".
LATELY_DAYS = 30

_LEAD = r"^(?:(?:please|hey|ok|okay|so|and|then|also|can you|could you)[, ]+)*"
_ABOUT = re.compile(
    _LEAD + r"(?:(?P<loose>tell me about)|summari[sz]e|sum up|recap|give me (?:a )?(?:summary|recap) of|what happened (?:in|at|during)|how did)"
    r" (?:the |my |our )?(?:last )?(?P<title>.+?)(?: go)?\W*$",
    re.I,
)
_MET = re.compile(_LEAD + r"who (?:have|did|had) (?:i|we) (?:met|meet)(?: with)? (?P<when>[^?.!]{3,30}?)\W*$", re.I)
#: A marker alone ("1." once the section is trimmed) is an empty row too.
_BULLET = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])(?:[ \t]+|$)")


def _capped(lines: list[str]) -> list[str]:
    more = len(lines) - SHOWN
    return [*lines[:SHOWN], *([f"- And {more} more in the note"] if more > 0 else [])]


def _written(meeting: Meeting, section: str) -> list[str]:
    """A section's lines as said, without the form's empty rows."""
    lines = (_BULLET.sub("", line).strip() for line in shape.section_text(meeting.content, section).split("\n"))
    return [f"- {wiki_plain(line)}" for line in lines if any(ch.isalnum() for ch in line)]


def _tasks(meeting: Meeting) -> list[str]:
    rows = sorted(shape.action_items(meeting.content), key=lambda a: a["done"])
    return [f"- {'Done' if a['done'] else 'Still open'}: {task_lines.said(a['text'])}" for a in rows]


def _came_to(meeting: Meeting) -> str:
    decided = [f"- Decided: {wiki_plain(d)}" for d in shape.section_items(meeting.content, shape.DECISIONS)]
    lines = [*_capped(_written(meeting, shape.NOTES)), *_capped(decided), *_capped(_tasks(meeting))]
    return "\n".join(lines)


def _headed(meeting: Meeting) -> str:
    from tessellate.ai import meetings_ask

    who = f", with {realise.join_items(list(meeting.attendees))}" if meeting.attendees else ""
    return f"{meetings_ask.said(meeting.title, meeting.id, meeting.at)}{who}."


def _others(earlier: int, ahead: list[Meeting]) -> str:
    from tessellate.ai import meetings_ask

    said = []
    if earlier:
        said.append(f"There {'is' if earlier == 1 else 'are'} {realise.count_noun(earlier, 'earlier meeting')} of that name.")
    if ahead:
        said.append(f"The next is {meetings_ask.when(ahead[0])}.")
    return " ".join(said)


def _about(session: Session, found: re.Match) -> str | None:
    from tessellate.ai import meetings_ask

    title = found.group("title")
    if found.group("loose") and " " not in title.strip():
        return None
    ahead, held = meetings_ask.titled(session, title)
    #: An empty meeting of that name never takes the question from the notes, unless a meeting is asked about.
    meant = meetings_ask.about_a_meeting(found.string)
    if held:
        came_to = _came_to(held[0])
        if not came_to and not meant:
            return None
        return "\n\n".join(filter(None, [_headed(held[0]), came_to or "Nothing is written in it yet.", _others(len(held) - 1, ahead)]))
    if ahead:
        agenda = _capped(_written(ahead[0], shape.AGENDA))
        if not agenda and not meant:
            return None
        return "\n\n".join([f"{_headed(ahead[0])[:-1]}, is still to come.", *(["**Agenda**\n" + "\n".join(agenda)] if agenda else [])])
    return None


def _stretch(words: str, today: date) -> tuple[date, date, str] | None:
    """The days a phrase names, and how it is said; None when it is anything but a time."""
    said = " ".join(words.casefold().split())
    if said in ("lately", "recently"):
        return today - timedelta(days=LATELY_DAYS), today, said
    bare = re.sub(r"^(?:in|over|on|during) (?:the )?", "", said)
    span = when_words.span(bare, today, "past")
    return (span[0], span[1], said) if span else None


def _by_person(session: Session, held: list[Meeting]) -> list[tuple[str, list[Meeting]]]:
    """Each person once however they are written, with the meetings they were in, the last one first."""
    directory, rows = people.known(session), {}
    for meeting in sorted(held, key=lambda m: m.starts, reverse=True):
        for name in meeting.attendees:
            person = directory.named(name)
            called = person.name if person else name.strip()
            link = f"[{called}](#/library/contacts/{person.contact})" if person and person.contact else called
            rows.setdefault(person or called.casefold(), (link, []))[1].append(meeting)
    return list(rows.values())


def _met(session: Session, found: re.Match) -> str | None:
    from tessellate.ai import meetings_ask

    now = meeting_people.now()
    stretch = _stretch(found.group("when"), now.date())
    if stretch is None:
        return None
    first, last, said = stretch
    held = [m for m in meeting_people.every(session) if m.ends < now and first <= m.starts.date() <= last]
    if not held:
        return f"No meeting note is dated {said}."
    rows = _by_person(session, held)
    many = f"{realise.count_noun(len(held), 'meeting')} {said}"
    if not rows:
        return f"You had {many}, and none of them lists who came."
    lines = []
    for called, met in rows[:PEOPLE_SHOWN]:
        more = f", and {realise.count_word(len(met) - 1)} more" if len(met) > 1 else ""
        lines.append(f"- {called}: {meetings_ask.said(met[0].title, met[0].id, met[0].at)}{more}")
    if (left := len(rows) - PEOPLE_SHOWN) > 0:
        lines.append(f"- And {left} more")
    return f"You met {realise.count_noun(len(rows), 'person')} in {many}:\n\n" + "\n".join(lines)


def answer(session: Session, question: str) -> str | None:
    """What a meeting came to, or who was met, or None when a sentence asks for neither."""
    if found := _MET.match(question):
        return _met(session, found)
    found = _ABOUT.match(question)
    return _about(session, found) if found else None
