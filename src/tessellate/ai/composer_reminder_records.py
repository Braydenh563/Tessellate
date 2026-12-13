"""Reminders as records (LEDGER L-chat-630): one row per reminder, done or open,
with the columns a question can pick, sort, filter or count by, for the shared
query reader (L-chat-627) to answer "which reminders did I finish", "my
reminders as a table with due date and status" or "what is my next reminder"
the way it answers decisions, amounts and runs.

A row is `{"text", "due", "made", "done", "status"}`: `due`, `made` and `done`
(when it was ticked off) are datetimes or None, and `status` is one of
`STATUSES`, worked out against the person's clock: done, else overdue when its
day has gone, today, or ahead. The source only reads what `chat_extra._reminders`
hands the composer; nothing here writes, and no date word is read here (the
reader asks `recognise`, tests/test_one_reader.py).
"""

from __future__ import annotations

import re
from datetime import datetime

#: What the records are called, one and many, as an answer says them.
NOUN = ("reminder", "reminders")
#: A question about these records names them.
SUBJECT = re.compile(r"\b(?:reminders?|alarms?)\b", re.I)

#: column -> (header, the words that pick it, kind). `kind` tells the reader how
#: to sort, filter and say the cells: "text", "time" (a datetime) or "word".
COLUMNS: dict[str, tuple[str, str, str]] = {
    "text": ("Reminder", r"reminders?|names?|text|titles?|what it says", "text"),
    "due": ("Due", r"due(?: dates?| times?| days?)?|deadlines?|when (?:it is|they are|each is) due", "time"),
    "made": ("Made", r"made|created|set|added|(?:the )?date (?:i |it was |they were )?(?:made|created|set|added)", "time"),
    "done": ("Done", r"done(?: dates?)?|finished|completed|ticked(?: off)?|when (?:i )?(?:finished|completed|did) (?:it|them)", "time"),
    "status": ("Status", r"status(?:es)?|states?", "word"),
}
#: The columns a list or table shows when none is named: what and when.
DEFAULT = ("text", "due")
#: The time column a month, "oldest" or "next" means unless the question names another.
WHEN = "due"
#: The column a record is named by in a sentence ("“Call the bank”").
NAME = "text"

#: status -> the words that ask for it. "Open" is every status but done.
STATUSES: dict[str, str] = {
    "done": r"done|finished|completed|ticked(?: off)?|closed",
    "overdue": r"overdue|late|missed|past due",
    "today": r"due (?:by )?the day|for the day",
    "ahead": r"ahead|upcoming|coming up|still to come|in the future",
}
OPEN = r"open|outstanding|pending|waiting|unfinished|not (?:yet )?done|left"
#: Only the open ones unless a question asks for done ones or for every status:
#: "what reminders do I have" means what is still to do.
OPEN_BY_DEFAULT = True


def status(row: dict, now: datetime) -> str:
    """"done", "overdue", "today" or "ahead" for one reminder on `now`'s clock."""
    if row.get("done"):
        return "done"
    due = row.get("due_at")
    if not isinstance(due, datetime):
        return "ahead"
    gap = (due.date() - now.date()).days
    return "overdue" if gap < 0 else "today" if gap == 0 else "ahead"


def rows(reminders: list[dict], now: datetime) -> list[dict]:
    """Every reminder the composer was handed, as a record, soonest due first."""
    out = []
    for r in reminders:
        text = " ".join(str(r.get("text") or "").split())
        if not text:
            continue
        out.append({
            "text": text,
            "due": r.get("due_at") if isinstance(r.get("due_at"), datetime) else None,
            "made": r.get("created_at") if isinstance(r.get("created_at"), datetime) else None,
            "done": (r.get("done_at") if isinstance(r.get("done_at"), datetime) else None) if r.get("done") else None,
            "status": status(r, now),
            "id": r.get("id"),
        })
    return sorted(out, key=lambda row: (row["due"] is None, row["due"] or now))
