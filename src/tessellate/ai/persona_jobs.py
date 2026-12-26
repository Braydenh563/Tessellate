"""What Coach and Analyst do besides sounding like themselves (L-chat-952).

Their prompts promise "one concrete next step" (Coach) and a clear
organisation of numbers (Analyst); the no-model composer only dressed the
answer. Both add a plain block under the notes' own answer, never a line the
notes do not support: Coach names the nearest open reminder that shares a
word with what the answer cites, Analyst lists the answer's sentences that
hold a number. Anything else returns the text as it came.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.reminder_private import PRIVATE_REMINDER, reminder_texts
from tessellate.core.database import Reminder
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.core.calendar_words import localised_days

_WORD = re.compile(r"[a-z]{4,}")
_DIGIT = re.compile(r"\d")
_SENTENCE = re.compile(SENTENCE_END + r"\s+")
_STOP = frozenset("that this with from have your what when about there their them been were will would could should".split())


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP}


def next_step(session: Session, text: str, titles: Iterable[str], now: datetime) -> str | None:
    """"Next step: ..." from the nearest open reminder sharing a word with the
    answer or the notes it cites; None when none does."""
    mine = _words(text) | _words(" ".join(titles))
    rows = session.scalars(
        select(Reminder).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None), Reminder.due_at >= now.replace(tzinfo=None)).order_by(Reminder.due_at).limit(60)
    ).all()
    texts = reminder_texts(session, rows)
    for row in rows:
        said = texts[row.id]
        if said != PRIVATE_REMINDER and _words(said) & mine:
            return f"Next step: {said.strip().rstrip('.')}, due {localised_days(f'{row.due_at:%a} {row.due_at.day} {row.due_at:%b}')}."
    return None


def figures(text: str) -> str | None:
    """The answer's number-bearing sentences as a list, when there are two or
    more; None otherwise (a single figure needs no list)."""
    rows: list[str] = []
    for para in text.split("\n\n"):
        for sentence in _SENTENCE.split(para.strip()):
            line = sentence.strip()
            if _DIGIT.search(line) and 8 <= len(line) <= 160 and line not in rows:
                rows.append(line)
    return "Figures:\n" + "\n".join(f"- {r}" for r in rows[:6]) if len(rows) >= 2 else None
