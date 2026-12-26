"""What an edit of a note's text does to the reminders of its task lines (`entry/task_ticks.py` is the other way round).

A task and its reminder are joined by their words alone, so an edit made in the note, not in the Tasks view, used to
part them: a ticked action item went on ringing, and a reworded one was offered a second reminder. The text is read
before and after: a box ticked or unticked finishes or reopens its reminder, a reworded line hands its words on, and a
new day in the words moves a reminder that was set from the old one. Two tasks with the same words are left alone:
nothing says which of them the reminder is."""

from __future__ import annotations

import difflib
from collections import Counter
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.core import clock, config, deps
from tessellate.entry import meeting_reminder, task_lines
from tessellate.repo import reminders as reminder_repo

#: A line changed by less than half is the same task reworded; past that it is another task in its place.
SAME_TASK = 0.5


def _tasks(text: str) -> dict[str, dict]:
    """Each task by its folded words, those said once, in the order written."""
    tasks = list(task_lines.flat(task_lines.parse(text)))
    said = Counter(task_lines.key(task["text"]) for task in tasks)
    return {key: task for task in tasks if said[key := task_lines.key(task["text"])] == 1}


def _became(was: dict[str, dict], now: dict[str, dict]) -> dict[str, str]:
    """Old words to new, for the tasks both texts hold: the same words, or a line reworded in its place."""
    pairs = {key: key for key in was if key in now}
    old, new = list(was), list(now)
    for op, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op != "replace" or b - a != d - c:
            continue
        for before, after in zip(old[a:b], new[c:d], strict=True):
            fresh = before not in now and after not in was
            if fresh and difflib.SequenceMatcher(None, before, after, autojunk=False).ratio() >= SAME_TASK:
                pairs[before] = after
    return pairs


def _day_said(words: str, at: datetime) -> datetime | None:
    """The one time a task's words name, read at `at`."""
    from tessellate.ai import reminder_parser

    said = reminder_parser.due_said(words, at)
    if not said or said.get("ask"):
        return None
    due = said["due_at"]
    return clock.naive_utc(due if due.tzinfo else due.replace(tzinfo=at.tzinfo))


def _move_with_words(session: Session, reminder, old: str, new: str) -> None:  # noqa: ANN001
    """"by Friday" made "by Monday": moved only when Friday is where the words had put it, never a time set by hand.
    The old words are read as of when they placed it, so a second rewording is followed like the first."""
    now = config.user_now(deps.get_config())
    read_at = reminder_repo.words_read_at(session, reminder).astimezone(now.tzinfo)
    due = clock.naive_utc(reminder.due_at)
    #: New words for the same day (a comma, a priority) move nothing.
    if _day_said(old, read_at) != due or _day_said(new, read_at) == due:
        return
    to = _day_said(new, now)
    if to and to > clock.naive_utc(now):
        reminder_repo.move(reminder, to)
        reminder_repo.moved_by_words(session, reminder, now)


def reopened(rows: list, words: str):  # noqa: ANN201
    """The finished reminder an unticked task takes back: the last one of its words, and none when one is open."""
    same = [r for r in rows if task_lines.key(r.text or "") == task_lines.key(words)]
    last = max(same, key=lambda r: clock.naive_utc(r.due_at), default=None)
    if last is None or not all(r.done for r in same):
        return None
    last.done = False
    return last


def _finish(session: Session, reminder) -> None:  # noqa: ANN001
    offset = config.user_now(deps.get_config()).utcoffset()
    reminder_repo.complete(session, reminder, int(offset.total_seconds() // 60) if offset else 0)


def _carried(session: Session, reminder, old: dict, new: dict) -> bool:  # noqa: ANN001
    """The reminder given its task's new words and its tick; whether either was new to it."""
    reworded = task_lines.key(old["text"]) != task_lines.key(new["text"])
    ticked = new["done"] and not old["done"] and not reminder.done
    if reworded:
        if not reminder.done:
            _move_with_words(session, reminder, old["text"], new["text"])
        reminder.text = task_lines.said(new["text"])
    if ticked:
        _finish(session, reminder)
    return reworded or ticked


def _moved(session: Session, rows: list, before: str, after: str) -> set[int]:
    """The ids of the note's reminders its new text took along."""
    was, now = _tasks(before), _tasks(after)
    pairs = {old: now[new] for old, new in _became(was, now).items()}
    named = [(r, key) for r in rows if (key := task_lines.key(r.text or "")) in pairs]
    moved = {r.id for r, key in named if _carried(session, r, was[key], pairs[key])}
    unticked = [task["text"] for key, task in pairs.items() if was[key]["done"] and not task["done"]]
    return moved | {back.id for words in unticked if (back := reopened(rows, words))}


def follow(session: Session, entry, before: str) -> int:  # noqa: ANN001
    """How many of the note's reminders the edit from `before` took with it."""
    after = entry.content or ""
    if entry.is_private or entry.is_board or after == before:
        return 0
    if not (rows := reminder_repo.on_note(session, entry.id)):
        return 0
    moved = _moved(session, rows, before, after) | meeting_reminder.follow(rows, before, after)
    if moved:
        session.commit()
    return len(moved)
