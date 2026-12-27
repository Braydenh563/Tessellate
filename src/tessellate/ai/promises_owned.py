"""An action item with somebody's name on it is owed by them: `- [ ] Send the deposit form @Priya by Friday`, in a meeting.

Everywhere else a tick box is the writer's own ("- [ ] Call @Priya" is theirs to do), so only a meeting's lines are read
this way (`entry/meetings.py`: the owner is the `@Name`), and only where the name stands beside the task and not inside
it: "Send @Priya the form" and "Talk to @Priya" are said of the person, not to them."""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai.promises_read import _GIVE, _MAX_SENTENCE, THEIRS, Line, _short, timed, words_of
from tessellate.entry import meetings
from tessellate.entry.manager_text import wiki_plain
from tessellate.entry.task_lines import shown, strip_cite

#: `@Priya`, `@Priya Shah`, or the link a picked name writes: `[[@Priya Shah]]`, `[[@Priya Shah#4|@Priya Shah]]`.
_NAME = r"(?:\[\[@(?P<link>[^\[\]|#\n]{1,90})[^\[\]\n]{0,120}\]\]|(?<![\w@])@(?P<bare>[^\W\d_][\w'’-]{0,39}(?: [A-Z][\w'’-]{0,39})?))"
_FIRST = re.compile(rf"^{_NAME}\s*(?:[:,]\s*)?(?:to\s+|will\s+|should\s+)?")
_LAST = re.compile(rf"\s*[(,:]?\s*{_NAME}\)?$")
#: Words a name after them belongs to: "Send it to @Priya".
_LEADS_ON = re.compile(r"(?:^|\s)(?:to|with|for|from|about|of|by|at|and|or|on|ask|tell|remind|call|ring|phone|text|email|message|meet|thank|invite|chase|brief)$", re.IGNORECASE)
#: A verb done to a person, when it is all there is before the name ("Pay @Priya", "book a room and interview @Priya"):
#: the name is its object. After any other words it is a noun of the task ("Send the update @Priya").
_DONE_TO = re.compile(
    r"(?:^|(?:\band|\bthen|[,;])\s)\s*(?:(?:please|also|then)\s+)*(?:pay|visit|update|interview|see|contact|help|welcome|train|coach|onboard|support|"
    r"nudge|ping|congratulate|reimburse|greet|introduce|include|copy|inform|notify|consult|join|shadow|hire)$",
    re.IGNORECASE,
)
#: Who is copied in is part of the task, not who owes it.
_COPIED = re.compile(r"(?:^|[\s(])cc:?$", re.IGNORECASE)
_DEED = re.compile(rf"(?:{_GIVE})\b", re.IGNORECASE)


def _owned(text: str) -> tuple[str, str] | None:
    """The owner and the task without them, or None where the name is part of the task."""
    if found := _FIRST.match(text):
        rest = text[found.end() :]
    elif found := _LAST.search(text):
        rest = text[: found.start()]
        if any(part.search(rest) for part in (_LEADS_ON, _DONE_TO, _COPIED)):
            return None
    else:
        return None
    rest = rest.strip(" .,;:")
    return ((found["link"] or found["bare"]).strip(), rest) if rest else None


def read(content: str, written: datetime) -> list[Line]:
    """What a meeting's action items say somebody owes, in their order; none for any other note."""
    if "@" not in content or not meetings.is_meeting(content):
        return []
    lines = []
    for item in meetings.action_items(content):
        words = strip_cite(shown(item["text"]))[:_MAX_SENTENCE]
        text, due, guess = timed(words, written)
        if (owned := _owned(text.strip(" .,;"))) is None:
            continue
        who, task = owned
        deed = _DEED.match(task)
        lines.append(
            Line("makes", THEIRS, who, _short(wiki_plain(task)), words, words_of(task, besides=who), due, item["done"], item["line"],
                 (who,), deed=deed.group(0).lower() if deed else "", guess=guess)
        )
    return lines


def _agenda(content: str, lines: list[Line]) -> set[int]:
    """The lines of a meeting's agenda: what is to be talked about, not what anyone said they would do. The next
    meeting's agenda carries the last one's open jobs, and each read again as "Came up again" (L-general-12003)."""
    if not lines or not meetings.is_meeting(content):
        return set()
    span = meetings._sections(content).get(meetings.AGENDA)
    return set(range(*span)) if span else set()


def over(lines: list[Line], content: str, written: datetime) -> list[Line]:
    """A note's reading with its owned action items in place of what their lines were read as."""
    owned = read(content, written)
    taken = {line.at for line in owned} | _agenda(content, lines)
    return sorted([*(line for line in lines if line.at not in taken), *owned], key=lambda line: line.at)
