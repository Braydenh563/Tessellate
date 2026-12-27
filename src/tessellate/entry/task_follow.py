"""What an edit of a note's text does to the reminders of its task lines (`entry/task_ticks.py` is the other way round).

A task and its reminder are joined by their words alone, so an edit made in the note, not in the Tasks view, used to
part them: a ticked action item went on ringing, and a reworded one was offered a second reminder. The text is read
before and after: a box ticked or unticked finishes or reopens its reminder, a reworded line hands its words on, and a
new day in the words moves a reminder that was set from the old one. A reminder made from a day a note names is called
without it ("Buy bulbs" of "Buy bulbs by 12 January"), so it is known by its job, and any line's new day moves the
reminder on its old one, a task's or not. Two tasks with the same words are left alone:
nothing says which of them the reminder is."""

from __future__ import annotations

import difflib
from collections import Counter
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.core import clock, config, deps
from tessellate.entry import meeting_reminder, task_lines, timewords
from tessellate.entry.reminder_events import MEETING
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
    same = [r for r in rows if task_lines.key(r.text or "") == task_lines.key(words)] or [r for r in rows if _same_job(r.text, words)]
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
        #: Called by the job alone, it keeps its name while the line is still that job.
        if task_lines.key(reminder.text or "") == task_lines.key(old["text"]) or not _same_job(reminder.text, new["text"]):
            reminder.text = task_lines.said(new["text"])
    if ticked:
        _finish(session, reminder)
    return reworded or ticked


def _same_job(one: str | None, other: str) -> bool:
    from tessellate.ai.done_jobs import same_job

    return same_job(one or "", other)


def _task_of(reminder, was: dict[str, dict]) -> str | None:  # noqa: ANN001
    """The task a reminder is for: the one of its very words, else the only one that is its job."""
    if (key := task_lines.key(reminder.text or "")) in was:
        return key
    alike = [key for key, task in was.items() if _same_job(reminder.text, task["text"])]
    return alike[0] if len(alike) == 1 else None


def _moved(session: Session, rows: list, before: str, after: str) -> set[int]:
    """The ids of the note's reminders its new text took along."""
    was, now = _tasks(before), _tasks(after)
    pairs = {old: now[new] for old, new in _became(was, now).items()}
    named = [(r, key) for r in rows if (key := _task_of(r, was)) in pairs]
    moved = {r.id for r, key in named if _carried(session, r, was[key], pairs[key])}
    unticked = [task["text"] for key, task in pairs.items() if was[key]["done"] and not task["done"]]
    return moved | {back.id for words in unticked if (back := reopened(rows, words))}


def _changed(old: list[str], new: list[str]) -> tuple[list[str], list[str]]:
    """Both without the lines they begin and end with alike: matching a long note's every line is slow."""
    head = next((i for i, (a, b) in enumerate(zip(old, new, strict=False)) if a != b), min(len(old), len(new)))
    old, new = old[head:], new[head:]
    tail = next((i for i, (a, b) in enumerate(zip(reversed(old), reversed(new), strict=False)) if a != b), min(len(old), len(new)))
    return old[:len(old) - tail], new[:len(new) - tail]


def _redated(before: str, after: str, read_at: datetime, now: datetime) -> list[tuple[str, timewords.Mention, timewords.Mention]]:
    """(the old line, its old day, its new day) of each line whose one day, or the hour on it, was written again."""
    old, new, out = *_changed(before.split("\n"), after.split("\n")), []
    for op, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op != "replace" or b - a != d - c:
            continue
        for was, is_now in zip(old[a:b], new[c:d], strict=True):
            if difflib.SequenceMatcher(None, was, is_now, autojunk=False).ratio() < SAME_TASK:
                continue
            said = {(m.at, m.time): m for m in timewords.find(was, read_at) if m.precision in _DAYS}
            says = {(m.at, m.time): m for m in timewords.find(is_now, now) if m.precision in _DAYS}
            gone, come = said.keys() - says.keys(), says.keys() - said.keys()
            if len(gone) == len(come) == 1:
                out.append((was, said[gone.pop()], says[come.pop()]))
    return out


#: What is a day to be reminded on; a month or a year is not.
_DAYS = ("day", "minute", "range")


def _new_time(due: datetime, was: timewords.Mention, now_said: timewords.Mention) -> datetime:
    """Where a reminder on the old day goes: the same hour on the new one, or the line's new hour when it rang at the
    old. One set ahead of the day by its own words keeps its distance."""
    to = due + timedelta(days=(now_said.at - was.at).days)
    if now_said.time and (was.time is None or due.time() == was.time):
        to = to.replace(hour=now_said.time.hour, minute=now_said.time.minute)
    return to


def _is_its(reminder, due: date, line: str, was: timewords.Mention, before: str) -> bool:  # noqa: ANN001
    """Whether the reminder was set from this day of this line: on the day, in the line's words or the only line that
    names it; or ahead of it, saying the day itself ("Passport expires 3 March", rung in February)."""
    if due != was.at:
        return due < was.at and was.phrase in (reminder.text or "")
    return _same_job(reminder.text, line) or before.count(was.phrase) == 1


def _follow_days(session: Session, rows: list, before: str, after: str, but: set[int]) -> set[int]:
    """The reminders on a day a line named that names another now. One the person moved off that day stays."""
    waiting = [r for r in rows if not r.done and r.id not in but and r.kind != MEETING and (r.recurring or "none") == "none"]
    if not waiting:
        return set()
    now, moved = config.user_now(deps.get_config()), set()
    for reminder in waiting:
        read_at = reminder_repo.words_read_at(session, reminder).astimezone(now.tzinfo).replace(tzinfo=None)
        due = clock.aware_utc(reminder.due_at).astimezone(now.tzinfo)
        for line, was, says in _redated(before, after, read_at, now.replace(tzinfo=None)):
            if not _is_its(reminder, due.date(), line, was, before) or (to := _new_time(due, was, says)) <= now:
                continue
            reminder_repo.move(reminder, to.astimezone(now.tzinfo))
            reminder_repo.moved_by_words(session, reminder, now)
            reminder.text = (reminder.text or "").replace(was.phrase, says.phrase)
            moved.add(reminder.id)
            break
    return moved


def _retimed(rows: list, dues: dict[int, datetime]) -> list:
    """Those of `rows` that no longer ring when `dues` says they did."""
    return [r for r in rows if r.id in dues and clock.aware_utc(r.due_at) != dues[r.id]]


def follow(session: Session, entry, before: str) -> tuple[int, list[dict]]:  # noqa: ANN001
    """How many of the note's reminders the edit from `before` took with it, and those it gave another time: the page
    says so, with the way back."""
    after = entry.content or ""
    if entry.is_private or entry.is_board or after == before:
        return 0, []
    if not (rows := reminder_repo.on_note(session, entry.id)):
        return 0, []
    dues = {r.id: clock.aware_utc(r.due_at) for r in rows if not r.done}
    moved = _moved(session, rows, before, after) | meeting_reminder.follow(rows, before, after)
    moved |= _follow_days(session, rows, before, after, {r.id for r in _retimed(rows, dues)})
    if moved:
        session.commit()
    return len(moved), [
        {"id": r.id, "text": r.text, "was": dues[r.id].isoformat(), "due_at": clock.aware_utc(r.due_at).isoformat()}
        for r in _retimed(rows, dues) if not r.done and (r.recurring or "none") == "none"
    ]
