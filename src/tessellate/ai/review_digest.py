"""The week's and the day's review, said once (composer audit 2, G4).

"Weekly review", "how was my week", "summarise my week", "daily review" and
the dashboard's Digest with no model are one writer: `composer_voice.week_review`
for what was written (by subject, not by event), then the reminders. Reminders
made are a count, never a list; overdue and next are titles with their days.
Every clause is a count or a title, so it can be checked by opening it."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity, composer_extra, composer_voice, notebook_stats, realise, reminder_private
from tessellate.ai.review_words import kind  # noqa: F401  (the review words live in a leaf the Guide also reads)

def _notes(session: Session, start: date, zone, end: date | None = None) -> list[dict]:  # noqa: ANN001
    """Notes made from `start` (to `end`, when given) on the person's clock; no
    private note, board, map topic or draft. Both bounds are in SQL with a
    day's slack for the zone, so a span far in the past reads its own days,
    not every note since."""
    from tessellate.core.database import Category, Entry

    lo = datetime.combine(start, time(0))
    hi = datetime.combine(end + timedelta(days=1), time(0)) if end is not None else None
    bound = [Entry.created_at < hi + timedelta(days=1)] if hi is not None else []
    rows = session.execute(
        select(Entry.id, Entry.content, Entry.created_at, Category.name)
        .select_from(Entry)
        .outerjoin(Category, Category.id == Entry.category_id)
        .where(Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == False,  # noqa: E712
               Entry.map_topic == False, Entry.is_draft == False,  # noqa: E712
               Entry.created_at >= lo - timedelta(days=1), *bound)
        .order_by(Entry.created_at)
    ).all()
    out = []
    for ident, content, made, category in rows:
        local = activity._local(made, zone)
        if local is not None and local >= lo and (hi is None or local < hi):
            out.append({"id": ident, "content": content or "", "created_at": local.isoformat(), "category": category or ""})
    return out


#: What a reminder's words keep when the parser lifts its date out ("when I get
#: home , probably around"): words that only lead into a date.
_DATE_STUB = re.compile(r"(?<![\s,;:])(?:[\s,;:]+(?:probably|maybe|perhaps|around|about|at|on|by|before|for|until|till))+[\s,;:.]*$", re.I)


#: "play golf at at Boomerang Hills": a time was lifted out from between the two.
_TWICE = re.compile(r"\b(at|on|in|to|by|for|with|the|a)\s+\1\b", re.I)


def _reminder_words(text: str) -> str:
    """A reminder's text as the digest says it: no space before a comma and no
    dangling lead-in to a date that is said beside it."""
    words = re.sub(r"\s+([,.;:!?])", r"\1", realise.cut_title(_TWICE.sub(r"\1", text or ""), 80))
    return _DATE_STUB.sub("", words).rstrip(" ,;:") or words


#: Titles named in one line before "and N more".
_NAMED = 3


def _listed(names: list[str]) -> str:
    more = len(names) - _NAMED
    return ", ".join(names[:_NAMED]) + (f" and {activity._n(more)} more" if more > 0 else "")


def _named(rows: list, today: date, zone) -> str:  # noqa: ANN001
    """Reminder titles with the day each falls on, "today" and "tomorrow" said so."""
    said = []
    for r in rows[:_NAMED]:
        due = activity._local(r.due_at, zone).date()
        when = "today" if due == today else "tomorrow" if due == today + timedelta(days=1) else activity._say_day(due, today)
        said.append(f"{_reminder_words(r.text)} (due {when})")
    more = len(rows) - len(said)
    return "; ".join(said) + (f"; and {activity._n(more)} more" if more > 0 else "") + "."


def _reminders(session: Session) -> list:
    """Every reminder with the words a lister may show, never those of one on a private note (`reminder_texts`)."""
    from tessellate.core.database import Reminder

    rows = session.scalars(select(Reminder).where(Reminder.deleted_at.is_(None)).order_by(Reminder.due_at)).all()
    texts = reminder_private.reminder_texts(session, rows)
    return [SimpleNamespace(text=texts[r.id], due_at=r.due_at, created_at=r.created_at, done=r.done, done_at=r.done_at) for r in rows]


def _unlinked(session: Session) -> set[int]:
    from tessellate.entry import paths

    try:
        return set(paths.orphans(paths.build(session, include_private=False)))
    except Exception:  # noqa: BLE001  # the review stays, without the loose-notes line
        return set()


#: The lead to a job in the reader's own sentence: "I still need to buy ..." is the job "Buy ...".
_STILL_TO = re.compile(r"^(?:i|we)(?:['’](?:ve|ll|m))?\s+(?:(?:still|also|really|just|have|has|got|need|want|going|will|must|should|to)\s+)+", re.I)


def _job(quote: str) -> str:
    """A promise as the job it was, in the words it was made in, quoted."""
    said = _reminder_words(_STILL_TO.sub("", quote).rstrip(" ."))
    return f"“{said[:1].upper()}{said[1:]}”"


def _promises_kept(session: Session, notes: list[dict], start: date, zone) -> list[str]:  # noqa: ANN001
    """What was said would be done and since has been: marks each note's sentence as `finished`, and answers
    what was finished since `start`, in its own words."""
    from tessellate.ai import promises

    by_id = {note["id"]: note for note in notes}
    kept = []
    for promise in promises.ledger(session).promises:
        if not promise.closed:
            continue
        for said in promise.said:
            if note := by_id.get(said.entry_id):
                note.setdefault("finished", []).append(said.line.quote)
        if promise.side == promises.MINE and promise.settled_at and (d := activity._local(promise.settled_at, zone)) and d.date() >= start:
            kept.append(_job(promise.said[0].line.quote))
    return kept


def _counts(rows: list, start: date, today: date, zone, *, ticked: bool = False) -> str:  # noqa: ANN001
    """"Reminders: 4 made, 1 done." as counts, or "" when neither. `ticked`: the done ones were named already."""
    local = activity._local
    made = sum(1 for r in rows if (m := local(r.created_at, zone)) and start <= m.date() <= today)
    done = sum(1 for r in rows if r.done and (d := local(r.done_at, zone)) and start <= d.date() <= today)
    bits = ([f"{made} made"] if made else []) + ([f"{done} done"] if done and not ticked else [])
    return "Reminders: " + ", ".join(bits) + "." if bits else ""


def _reminder_lines(rows: list, start: date, today: date, zone, *, ahead: int, ticked: bool = False) -> list[str]:  # noqa: ANN001
    """Made and done as counts; overdue and next as titles with their days."""
    due = lambda r: activity._local(r.due_at, zone).date()  # noqa: E731
    open_ = [r for r in rows if not r.done]
    late = [r for r in open_ if due(r) < today]
    coming = [r for r in open_ if today <= due(r) <= today + timedelta(days=ahead)]
    return [
        line
        for line in (
            _counts(rows, start, today, zone, ticked=ticked),
            f"Overdue: {_named(late, today, zone)}" if late else "",
            f"Next: {_named(coming, today, zone)}" if coming else "",
        )
        if line
    ]


def week_window(today: date) -> tuple[date, str]:
    """The week a review reads: the one week (Monday to Sunday, `recognise_windows.week_bounds`,
    L-chat-336) up to today, said "this week", as the count and "what happened this week" read it
    (L-chat-484). On its first day that is one day, so the seven days to today are read and said so,
    as a weekend's "this week" ahead is the coming seven (`composer_plan.window`, C50)."""
    from tessellate.ai import recognise_windows

    monday = recognise_windows.week_bounds(today)[0]
    return (monday, "this week") if monday < today else (today - timedelta(days=6), "in the last seven days")


def _ticked_off(rows: list, start: date, today: date, zone) -> list[str]:
    return [r.text for r in rows if r.done and (d := activity._local(r.done_at, zone)) and start <= d.date() <= today]


def _finished(rows: list, kept: list[str], start: date, today: date, zone) -> list[str]:
    """What was ticked off from `start` to `today`: reminders, then promises kept that no reminder says already."""
    done = [_reminder_words(text) for text in reminder_private.sayable(_ticked_off(rows, start, today, zone))]
    said = {text.casefold() for text in done}
    return done + [what for what in kept if what.strip("“”").casefold() not in said]


def week(session: Session, now: datetime, *, headed: bool = False) -> str:
    """The week to today as a review, each thing said once. `headed`: a "This week" heading stands over it."""
    today, zone = now.date(), now.tzinfo or timezone.utc
    start, said = week_window(today)
    notes, rows = _notes(session, start, zone), _reminders(session)
    done = _finished(rows, _promises_kept(session, notes, start, zone), start, today, zone)
    told = composer_extra.composer_happened.told_ids(notes, done) | {n["id"] for n in notes if composer_extra.composer_happened.only_finished(n)}
    paras = [composer_voice.week_review(notes, today=today, unlinked=_unlinked(session), since=start if said == "this week" else None, told=told)["text"].strip()] if notes else []
    #: What the week held comes before its counts (L-chat-485).
    paras[:0] = [lead] if (lead := composer_extra.composer_happened.happened(notes, done, "" if headed else said)) else []
    #: One on a private note is counted and never named, so the count is still said.
    kept_back = reminder_private.PRIVATE_REMINDER in _ticked_off(rows, start, today, zone)
    tail = _reminder_lines(rows, start, today, zone, ahead=7, ticked=0 < len(done) <= _NAMED and not kept_back)
    if not paras and not tail:
        return f"Nothing was written or finished {said}."
    if not paras:
        paras.append(f"No notes were written {said}.")
    return "\n\n".join(paras + (["\n".join(tail)] if tail else []))


def span(session: Session, start: date, end: date, now: datetime) -> tuple[str, list[dict]]:
    """The days from `start` to `end` as a review, and the notes in them,
    oldest first (L-timeline-2: a span brushed on the timeline's strip)."""
    zone = now.tzinfo or timezone.utc
    notes = _notes(session, start, zone, end)
    said = composer_voice.span_review(notes, start=start, end=end, today=now.date(), unlinked=_unlinked(session))
    return said["text"].strip(), notes


def day(session: Session, now: datetime) -> str:
    """Today: what was written, what was ticked, what is due tonight and tomorrow."""
    today, zone = now.date(), now.tzinfo or timezone.utc
    notes = _notes(session, today, zone)
    rows = _reminders(session)
    if notes:
        names = [activity._link("note", n["id"], activity._note_name(n["content"])) for n in notes]
        parts = [f"You wrote {activity._n(len(notes))} {'note' if len(notes) == 1 else 'notes'} today: {_listed(names)}."]
    else:
        parts = ["You have not written a note today."]
    done = [r for r in rows if r.done and (d := activity._local(r.done_at, zone)) and d.date() == today]
    if done:
        parts.append(f"Done today: {_listed([_reminder_words(r.text) for r in done])}.")
    tail = _reminder_lines([r for r in rows if not r.done], today, today, zone, ahead=1)
    return "\n\n".join(parts + (["\n".join(tail)] if tail else []))


def reminder_note(session: Session, now: datetime) -> str:
    """The week's reminder lines as a sentence for the model's digest prompt,
    so its prose has what the composed review says; "" when there are none.
    What was finished since it was written goes with them: the note still says it is to do."""
    today, zone = now.date(), now.tzinfo or timezone.utc
    start = week_window(today)[0]
    kept = _promises_kept(session, [], start, zone)
    since = f" These have since been done, so never call them open: {_listed(kept)}." if kept else ""
    lines = _reminder_lines(_reminders(session), start, today, zone, ahead=7)
    return (" Reminders, say the overdue ones briefly: " + " ".join(lines) if lines else "") + since


def answer(question: str, session: Session, now: datetime) -> notebook_stats.StatAnswer | None:
    """The review a question asks for, or None for any other question."""
    from tessellate.ai import question_noise

    asked = kind(question_noise.repair(question_noise.tidy(question or "")))
    if asked is None:
        return None
    #: The notes the review read, by id, so a model can read them too (L-chat-495).
    start = week_window(now.date())[0] if asked == "week" else now.date()
    read = [{"id": n["id"]} for n in _notes(session, start, now.tzinfo or timezone.utc)]
    return notebook_stats.StatAnswer(kind="activity", text=(week if asked == "week" else day)(session, now), facts=read)
