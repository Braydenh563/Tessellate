"""Reminders as records (LEDGER L-chat-630), a source for the query reader
(`composer_records`, L-chat-627): "which reminders did I finish", "my reminders as
a table with due date and status", "what is my next reminder", "how many have I
done this month" are read as one query over the reminders and answered with
exactly what was asked.

A row is `{"text", "due", "made", "done", "status"}` plus a flag per status: `due`,
`made` and `done` (when it was ticked off) are datetimes or None; `status` is
"done", "overdue", "due today" or "ahead" on the person's clock. The plain asks the
reminders already answered ("what reminders do I have", "due this month", "how many
are overdue") stay `composer_reminders`'s: `say` returns None for them, so the
reader leaves them to it. Nothing here writes; dates are read by `recognise_windows`.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, datetime

from tessellate.ai import recognise_windows
from tessellate.ai.composer_records import Column, Fetch, Query, Source

#: The words that ask for each status, each a flag on the row (`Query.only`).
_FLAGS = {
    "done": re.compile(r"\b(?:done|finished|finish|completed?|ticked(?: off)?|did i (?:finish|complete|do)|closed)\b", re.I),
    "overdue": re.compile(r"\b(?:overdue|late|missed|past due)\b", re.I),
    "open": re.compile(r"\b(?:open|outstanding|pending|waiting|unfinished|not (?:yet )?done)\b", re.I),
}
#: The status column, or every status: the done ones are shown too.
_EVERY = re.compile(r"\bstatus(?:es)?\b|\b(?:all|every one of|including (?:the )?done)\b", re.I)
#: "Next week", "in the next 3 days", "next month": a window, `composer_reminders`'s dated list checked against it
#: (tests/test_fact_check_1027.py), never the next reminder or the next 3 reminders.
_WINDOW = recognise_windows.NOT_A_WINDOW
_NEXT = re.compile(rf"\b(?:next{_WINDOW}|upcoming|soonest|coming up)\b", re.I)
_NEXT_N = re.compile(rf"\bnext{_WINDOW} (?P<n>\d{{1,2}}|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)
#: "Complete the dentist reminder", "please tick off buy milk": an act on a reminder, the act's own, never a read.
_ACT = re.compile(r"^\s*(?:(?:please|can you|could you)\s+)?(?:complete|finish|tick off|check off|mark|close|do)\b", re.I)
_MADE = re.compile(r"\b(?:i )?(?:made|set|created|added)\b", re.I)
_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def status(row: dict, now: datetime) -> str:
    """"done", "overdue", "due today" or "ahead" for one reminder on `now`'s clock."""
    if row.get("done"):
        return "done"
    due = row.get("due_at")
    if not isinstance(due, datetime):
        return "ahead"
    gap = (due.date() - now.date()).days
    return "overdue" if gap < 0 else "due today" if gap == 0 else "ahead"


def records(reminders: list[dict], now: datetime) -> list[dict]:
    """Every reminder the composer was handed, as a record, soonest due first."""
    out = []
    for r in reminders:
        text = " ".join(str(r.get("text") or "").split())
        if not text:
            continue
        said = status(r, now)
        out.append({
            "text": text,
            "due": r.get("due_at") if isinstance(r.get("due_at"), datetime) else None,
            "made": r.get("created_at") if isinstance(r.get("created_at"), datetime) else None,
            "done": (r.get("done_at") if isinstance(r.get("done_at"), datetime) else None) if r.get("done") else None,
            "status": said, "is_done": said == "done", "overdue": said == "overdue", "open": said != "done",
            "upcoming": said in ("due today", "ahead"),
        })
    return sorted(out, key=lambda row: (row["due"] is None, row["due"] or now))


def _rows(fetch: Fetch, today: date) -> list[dict]:
    return records(fetch.reminders(), datetime.combine(today, datetime.min.time()))


def _period(q: Query, today: date) -> Query:
    """A month or week read both ways: reminders fall due ahead as well as behind."""
    found = recognise_windows.span(q.period, today) if q.period else None
    return replace(q, start=found[0], end=found[1]) if found else q


def _only(text: str, q: Query) -> str:
    if _FLAGS["done"].search(text) and not re.search(r"\bnot (?:yet )?done\b", text, re.I):
        return "is_done"
    for flag in ("overdue", "open"):
        if _FLAGS[flag].search(text):
            return flag
    return "" if _EVERY.search(text) or q.pick or q.count and not q.only else "open"


def _asks(text: str, q: Query) -> bool:
    """Whether the wording asks what only the records answer; the plain open list, a count of
    overdue ones and what is due in a window stay `composer_reminders`'s."""
    if _ACT.match(text):
        return False
    done = bool(_FLAGS["done"].search(text)) and not re.search(r"\bnot (?:yet )?done\b", text, re.I)
    return bool(done or q.shape == "table" or q.columns or _NEXT.search(text) or q.pick or q.order or _general(q))


def _general(q: Query) -> bool:
    return bool(q.limit or q.offset or q.sort or q.group or q.agg or q.where or q.join)


def _next(text: str, q: Query) -> Query:
    """"Next" or "next three": the soonest still to come, one picked or n listed."""
    many = _NEXT_N.search(text)
    n = int(many.group("n")) if many and many.group("n").isdigit() else _WORDS.get(many.group("n").lower(), 1) if many else 1
    return replace(q, only="upcoming", order="oldest", pick="" if n > 1 else "next", limit=n if n > 1 else None)


def _named_columns(text: str, q: Query) -> tuple[str, ...]:
    """The columns asked for. "A table of my reminders" names the rows, not a column to show alone: it had no due day (audit 1222)."""
    return () if q.columns == ("text",) and not re.search(r"\b(?:just|only|names?|titles?)\b", text, re.I) else q.columns


def _shaped(text: str, q: Query, src: Source) -> tuple[Query, Source]:
    """The query as the reminders mean it: which ones, ordered by which time, how many."""
    only = _only(text, q)
    when = "made" if _MADE.search(text) and (q.pick or q.order) else "done" if only == "is_done" else "due"
    q = _next(text, q) if _NEXT.search(text) else replace(q, only=only)
    if when == "made" and q.pick:
        q = replace(q, only="")
    columns = _named_columns(text, q) or (("text", when) if when != "due" else ())
    columns = columns if not columns or "text" in columns else ("text", *columns)
    order = q.order or ("oldest" if when == "due" and not q.pick else "")
    return replace(q, columns=columns, order=order), replace(src, when=when, say=None)


def _say(q: Query, fetch: Fetch, today: date) -> str | None:
    """The reminders' own reading of the query, answered by the reader; None for the asks
    `composer_reminders` answers."""
    from tessellate.ai import composer_query  # the reader imports the sources; read lazily

    text = q.text
    if not _asks(text, q):
        return None
    shaped, src = _shaped(text, _period(q, today), SOURCE)
    if shaped.pick == "next":
        res = composer_query.run(replace(shaped, pick="first"), {SOURCE.name: src}, fetch, today)
        return res.text.replace("Your first reminder", "Your next reminder", 1) if res.rows else "You have no reminders waiting."  # the reminders readers' one empty line (realise, tool_say)
    said = composer_query.run(shaped, {SOURCE.name: src}, fetch, today).text
    if shaped.pick and src.when == "made":
        said = said.replace(f"Your {shaped.pick} reminder", f"The {shaped.pick} reminder you made", 1)
    return said or None


C = Column
SOURCE = Source(
    name="reminders", noun=("reminder", "reminders"), names=re.compile(r"\b(?:reminders?|alarms?)\b", re.I), rows=_rows,
    columns={"text": C("Reminder", ("reminder", "reminders", "name", "names", "text", "title", "what"), "text"),
             "due": C("Due", ("due", "due date", "due dates", "due time", "deadline", "deadlines"), "time"),
             "made": C("Made", ("made", "created", "set", "added", "when i made", "when i set"), "time"),
             "done": C("Done", ("done", "finished", "completed", "ticked off", "the date i did", "when i did", "date i did"), "time"),
             "status": C("Status", ("status", "statuses", "state"), "word")},
    default=("text", "due"), label="text", when="due", text=("text",),
    flags={"is_done": _FLAGS["done"], "overdue": _FLAGS["overdue"], "open": _FLAGS["open"], "upcoming": _NEXT}, say=_say)
