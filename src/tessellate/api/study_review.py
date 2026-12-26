"""Saved quizzes and flashcard decks come back for review on a spaced schedule (L-chat-3668).

Each saved set carries `{"box": 1..6, "due", "last"}` in its study mark (`study_sets`), a Leitner box over
the whole set: a quiz at four in five or better, or a deck run to the end, moves up a box and waits longer
(`INTERVALS` days); a weaker quiz is due tomorrow. A set never run is due the day after it was made.
"What's due for review" lists the due sets, each with the line that starts it as a chip, and counts the
note cards due in the review queue (`routes_review`). The schedule is data, so it reads the same with a
model or none (CHAT_PLAN decision 75). A set made from a note since made private is left out.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.core.database_base import utcnow
from tessellate.repo import review as review_repo
from tessellate.repo import study as repo

INTERVALS = (1, 3, 7, 14, 30, 60)
PASS = 0.8
MAX_LISTED = 8
MAX_CHIPS = 4
_KIND_SAID = {"quiz": "quiz", "deck": "flashcards"}

_ASKED = re.compile(
    r"^(?:(?:so|ok|okay|and|now|please|hey)[, ]+)*(?:"
    r"what(?:'s|’s|s| is| are)?\s+(?:due|up)\s+(?:for|to)\s+(?:review|revision|revise|study(?:ing)?)(?:\s+today)?"
    r"|what\s+(?:should|do|can)\s+i\s+(?:review|revise|study)(?:\s+(?:today|now|next))?"
    r"|(?:(?:show|open)\s+(?:me\s+)?)?(?:my\s+|the\s+)?(?:review|revision|study)\s+queue"
    r"|(?:is\s+(?:there\s+)?)?any(?:thing)?\s+(?:due\s+)?(?:to|for)\s+(?:review|revision|revise|study)(?:\s+today)?"
    r"|(?:which|what)\s+(?:of\s+my\s+)?(?:flash\s?cards|decks?|quiz(?:zes)?|sets?)\s+(?:are|is)\s+due(?:\s+(?:today|for review))?"
    r"|do\s+i\s+have\s+anything\s+(?:due\s+)?(?:to|for)\s+(?:review|revise|study)(?:\s+today)?"
    r")[?.!\s]*$",
    re.I,
)


def asked(question: str) -> bool:
    """Whether the turn asks what is due for review."""
    return bool(_ASKED.match(" ".join((question or "").split())))


def scheduled(review: dict | None, passed: bool, today: date) -> dict:
    """The review record after a run: up a box when it passed, back to box 1 when not."""
    box = min(int((review or {}).get("box") or 0) + 1, len(INTERVALS)) if passed else 1
    return {"box": box, "due": (today + timedelta(days=INTERVALS[box - 1])).isoformat(), "last": today.isoformat()}


def passed(record: dict) -> bool:
    """A quiz at four in five or better; a deck run to the end."""
    if record.get("reviewed"):
        return True
    answered = float(record.get("answered") or 0)
    return bool(answered) and float(record.get("score") or 0) / answered >= PASS


def _day_of(raw: object) -> date | None:
    try:
        return date.fromisoformat(str(raw or "")[:10])
    except ValueError:
        return None


def due_day(record: dict, made: datetime | None) -> date | None:
    """When a set is next due: its review record's day, else the day after it was made."""
    kept = _day_of((record.get("review") or {}).get("due"))
    if kept:
        return kept
    return made.date() + timedelta(days=1) if made else None


def _sets(session: Session) -> list[tuple[date, str, str, str]]:
    """(due day, kind, name, the line that starts it) for each saved set that may be named, oldest due first."""
    out, shown = [], repo.open_sources(session)
    for doc in repo.marked_rows(session):
        record = repo.record_of(doc.properties)
        day = due_day(record, doc.created_at) if record else None
        if not record or not day or doc.is_private or not shown(doc):
            continue
        name = doc.title.split(": ", 1)[-1]
        start = str(record.get("retake") or "").strip()
        start = start or (f"Study flashcards from {name}" if record["kind"] == "deck" else f"Quiz me on {name}")
        out.append((day, record["kind"], name, start))
    return sorted(out, key=lambda row: (row[0], row[2].casefold()))


def due(session: Session, today: date) -> list[tuple[date, str, str, str]]:
    return [row for row in _sets(session) if row[0] <= today]


def said_when(day: date, today: date) -> str:
    """How overdue a set is."""
    late = (today - day).days
    return "today" if late <= 0 else "yesterday" if late == 1 else f"{late} days ago"


def _cards_line(session: Session) -> str:
    count = review_repo.counts(session, utcnow())[0]
    if not count:
        return ""
    return f"{count} review card{'' if count == 1 else 's'} from your notes {'is' if count == 1 else 'are'} due too: open the command palette, Review due cards."


#: "What should I review today" asks what is worth going over, which the notes answer where no set is saved;
#: "what's due for review" asks for the queue.
_WORTH_IT = re.compile(r"\bshould i\b", re.I)


def events(session: Session, today: date, question: str = "") -> list[dict] | None:
    """The queue as the turn's answer, each due set's start line as a chip. None where nothing is kept to review and
    the question is of more than the queue."""
    every = _sets(session)
    rows = [row for row in every if row[0] <= today]
    cards = _cards_line(session)
    if not every and not cards and _WORTH_IT.search(question):
        return None
    if not rows:
        if every:
            day, _, name, _ = every[0]
            after = f" The next is due on {day.day} {day:%B}: {name}."
        else:
            after = " Save a quiz or a deck from Chat and it joins the queue."
        return [{"type": "answer", "delta": "\n\n".join(filter(None, [f"Nothing is due for review today.{after}", cards]))}]
    head = f"{len(rows)} saved set{'' if len(rows) == 1 else 's'} due for review:"
    lines = [f"- **{name}** ({_KIND_SAID[kind]}), due {said_when(day, today)}" for day, kind, name, _ in rows[:MAX_LISTED]]
    if len(rows) > MAX_LISTED:
        lines.append(f"- and {len(rows) - MAX_LISTED} more in the Library")
    return [{"type": "answer", "delta": "\n\n".join(filter(None, [head, "\n".join(lines), cards]))},
            {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [start for *_, start in rows[:MAX_CHIPS]]}}]
