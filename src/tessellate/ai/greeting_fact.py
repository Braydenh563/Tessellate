"""The one true thing a greeting names (L-chat-954 and L-chat-1106, the owner's
audit 2026-12-20: "greetings say nothing").

A greeting is two parts: a plain hello by the clock (`greeting_voice`), then
one fact from the notebook, in this order of preference: a reminder that is
overdue, the next one due today, yesterday's unfinished checklist, a
milestone (a streak, a round number of notes). An empty notebook has no
fact: the dashboard's hero says "Write your first note" (L-chat-957). Nothing true to say is no
fact, never a filler. The persona changes the hello's words, never the fact,
and the fact is not a count (the sub line holds the counts, L-chat-302).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from tessellate.core import task_line
from tessellate.core import clock
from tessellate.ai import due_summary, quote_marks, realise

#: A streak or a note total worth saying once it is reached exactly.
STREAKS = (7, 14, 30, 60, 100, 200, 365)
TOTALS = (50, 100, 250, 500, 1000, 2500, 5000)
#: A checklist older than this is history, not a thread.
THREAD_DAYS = 3
_MIDNIGHT = {"hour": 0, "minute": 0, "second": 0, "microsecond": 0}


@dataclass(frozen=True)
class Fact:
    kind: str  # overdue | due_today | thread | milestone
    text: str  # a whole sentence, no name
    said: str = ""  # the clock time inside `text`, when there is one
    at: str = ""  # and its moment, for the page to write its own way


def _reminder_words(text: str) -> str:
    """A reminder's own words cut to a name's length; a note's name comes from `study.note_title` (F13; outside the composer boundary)."""
    flat = realise.cut_title(str(text or "").strip().rstrip(".!?"), 60)
    return flat[:1].upper() + flat[1:]


def _quoted(text: str) -> str:
    """A reminder's words are an instruction ("Send the invoice"), so they are quoted to read as a name."""
    return f"\u201c{quote_marks.inner_quotes(_reminder_words(text))}\u201d"


def _ago(day, today) -> str:  # noqa: ANN001
    gap = (today - day).days
    if gap == 1:
        return "yesterday"
    if gap < 7:
        return f"on {day:%A}"
    return f"on {realise.day_and_month(day)}"


def _clock(moment: datetime) -> str:
    hour = moment.hour % 12 or 12
    return f"{hour}{f':{moment.minute:02d}' if moment.minute else ''}{'am' if moment.hour < 12 else 'pm'}"


def _due_today_fact(open_rows, today, now: datetime) -> Fact | None:  # noqa: ANN001
    now_naive = due_summary.wall(now, now)
    due = sorted(((due_summary.wall(due_summary._get(r, "due_at"), now), r) for d, r in open_rows if d == today), key=lambda x: x[0])  # noqa: SLF001
    if not due:
        return None
    at, row = next(((a, r) for a, r in due if a >= now_naive), due[0])
    title = _quoted(due_summary._get(row, "text"))  # noqa: SLF001
    if at.hour == 0 and at.minute == 0:
        return Fact("due_today", f"{title} is due today.")
    text = f"{title} {'is' if at >= now_naive else 'was'} due at {_clock(at)}{'' if at >= now_naive else ' today'}."
    #: The time apart too, so the page writes it its own way (the 12/24 hour setting).
    return Fact("due_today", text, said=_clock(at), at=at.isoformat())


def _reminder_fact(rows, now: datetime) -> Fact | None:  # noqa: ANN001
    today = due_summary.wall(now, now).date()  # the rule every surface shares
    open_rows = [(due_summary.day_of(r, now), r) for r in rows]
    open_rows = [(d, r) for d, r in open_rows if d is not None]
    #: The most recently overdue first: "yesterday" is a thing to do, last spring is a clean-up.
    late = sorted((x for x in open_rows if x[0] < today), key=lambda x: x[0], reverse=True)
    if late:
        day, row = late[0]
        return Fact("overdue", f"{_quoted(due_summary._get(row, 'text'))} was due {_ago(day, today)}.")  # noqa: SLF001
    return _due_today_fact(open_rows, today, now)


def _thread_fact(session, now: datetime) -> Fact | None:  # noqa: ANN001
    from sqlalchemy import select

    from tessellate.ai import study
    from tessellate.core.database import Entry
    from tessellate.repo import voice

    midnight = clock.naive_utc(now.replace(**_MIDNIGHT))
    rows = session.scalars(
        select(Entry).where(*voice.SHOWN, Entry.archived_at.is_(None), Entry.created_at < midnight, Entry.created_at >= midnight - timedelta(days=THREAD_DAYS))
        .order_by(Entry.created_at.desc()).limit(40)
    ).all()
    for entry in rows:
        content = entry.content or ""
        left = sum(1 for line in content.splitlines() if task_line.OPEN_TASK.match(line))
        if left:
            title = study.note_title(content, size=60) or "A note"
            return Fact("thread", f"{title} still has {realise.count_noun(left, 'open item')}.")
    return None


def _milestone_fact(facts) -> Fact | None:  # noqa: ANN001
    if facts.streak in STREAKS:
        return Fact("milestone", f"Today is day {facts.streak} of your capture streak.")
    if facts.total in TOTALS:
        return Fact("milestone", f"Your notebook now holds {facts.total} notes.")
    return None


def pick(session, now: datetime, facts) -> Fact | None:  # noqa: ANN001  # a Session, NotebookFacts
    """The first fact that is true right now, or None."""
    from tessellate.ai.reminder_private import spoken
    from tessellate.repo import reminders as reminder_repo

    try:
        found = _reminder_fact(spoken(session, reminder_repo.every(session, include_done=False, limit=300)), now)
    except Exception:  # noqa: BLE001  # the greeting never fails over a reminder
        found = None
    return found or _thread_fact(session, now) or _milestone_fact(facts)
