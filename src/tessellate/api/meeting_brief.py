"""What to know before a meeting, asked for in Ask and Chat: `meeting_before` in words, with no model.

"Prepare me for my next meeting", "what do I need to know before the harbour sync": the meeting sheet had this and the
chat, asked in so many words, had found nothing. With a model up the text is handed to it as facts (`chat_extra.read_events`)."""

from __future__ import annotations

import re
from datetime import date

from sqlalchemy.orm import Session

from tessellate.ai import meetings_ask, realise
from tessellate.api import meeting_before
from tessellate.entry import manager, meeting_people
from tessellate.entry.manager_text import wiki_plain


_WHICH = r"(?:(?:my |the |our )?(?:next |upcoming )?meeting(?: with (?P<who>[^\W\d_][\w'’ -]*?))?|(?:the |my |our )?(?P<title>.+?))"
_ASKED = re.compile(
    r"^(?:(?:please|hey|ok|okay|so|and|can you|could you)[, ]+)*"
    r"(?:(?:help me )?(?:prepare|prep|brief|ready|get)(?: me)?(?: ready| prepared)? (?:for|before)|"
    r"what (?:do|should|must) i (?:need to )?(?:know|remember|bring up|have ready) (?:for|before|at|in)|"
    r"what do i need (?:for|before))"
    rf" {_WHICH}\W*$",
    re.I,
)


def _day(iso: str) -> str:
    return realise.say_day(date.fromisoformat(iso[:10]), meeting_people.now().date())


def _last(last: dict) -> str:
    lines = [f"- Decided: {wiki_plain(words)}" for words in last["decisions"]] + [f"- Still open: {item['text']}" for item in last["open"]]
    if more := last["open_total"] - len(last["open"]):
        lines.append(f"- And {more} more still open there")
    return "\n".join([f"**Last time**, {meetings_ask.said(last['title'], last['id'], last['at'])}", *(lines or ["- Nothing was decided or left open"])])


def _promise(row: dict) -> str:
    due = f", {'was due' if row['overdue'] else 'due'} {_day(row['due'])}" if row["due"] else ""
    return f"- {'You' if row['side'] == 'mine' else 'They'} said {'you' if row['side'] == 'mine' else 'they'} would: [{row['what']}](#/notes/{row['entry_id']}){due}"


def _people(said: dict) -> list[str]:
    """A part for each person with something open or a birthday near."""
    rows = {person["name"]: [*map(_promise, person["promises"]), *([f"- And {person['more']} more"] if person["more"] else [])] for person in said["people"]}
    for born in said["birthdays"]:
        rows.setdefault(born["name"], []).append(f"- Birthday {_day(born['day'])}" + (f", turning {born['age']}" if born["age"] else ""))
    return ["\n".join([f"**{name}**", *lines]) for name, lines in rows.items() if lines]


def answer(session: Session, question: str) -> str | None:
    """What to know before the meeting a sentence names, or None when it names none still to come."""
    asked = _ASKED.match(" ".join((question or "").split()))
    meeting = meetings_ask.ahead(session, title=asked.group("title") or "", who=asked.group("who") or "") if asked else None
    if meeting is None:
        return None
    entry = manager.get_entry(session, meeting.id)
    said = meeting_before.before(session, entry)
    who = f", with {realise.join_items(list(meeting.attendees))}" if meeting.attendees else ""
    parts = [*([_last(said["last"])] if said["last"] else []), *_people(said)]
    nothing = "Your notes hold nothing else for it: no earlier meeting, and nothing open with anybody coming."
    title, when = meetings_ask.said(meeting.title, meeting.id, meeting.at).split("), ", 1)
    return "\n\n".join([f"{title}) is {when}{who}.", *(parts or [nothing])])
