"""One tick marks a job done everywhere (L-general-8403).

"I need to buy Lena a present" can be a promise in the list, a tick box in its note, a plan an insight has noticed and
the reminder made from it. The owner ticked it in one place and was told the next day it was still to do. `mark` is the
one way a job is marked done or opened again: whichever place it is ticked in, the promise, its boxes and its reminders
all follow, and every answer reads it as done (`ai/done_jobs.py`).
A job is a note and words of it, so a place needs to know nothing about the others.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import promises, promises_read
from tessellate.ai.done_jobs import job_words, same_job
from tessellate.repo import promises as rows
from tessellate.repo import reminders as reminder_rows

#: How many notes with tick boxes are looked through for a promise's own box: the newest, as Tasks reads them.
_BOXED = 500


def _promises(session: Session, entry_id: int | None, words: str, done: bool) -> list[promises.Promise]:
    """The promise these words are: one made in that note, with the one of the person's own that they name in full, whom
    it is to and all, wherever it was made. Two they could be is none."""
    ledger = promises.ledger(session)
    here, unsure = _made_here(ledger, entry_id, words)
    if unsure:
        return []
    #: A box ticked closes its own promise, and the same job said in a later note is a second one: the newest that is
    #: not yet as asked, so opening this year's present again does not open last year's.
    full = {_in_full(ledger, p) for p in here if p.side == promises.MINE} or {job_words(words)}
    twins = [p for p in ledger.promises if p.side == promises.MINE and p.closed != done and p not in here and _in_full(ledger, p) in full]
    return here + sorted(twins, key=lambda p: p.n)[-1:]


def _made_here(ledger: promises.Ledger, entry_id: int | None, words: str) -> tuple[list[promises.Promise], bool]:
    """The promise of a note that `words` are, and whether they could be several."""
    alike = [p for p in ledger.promises if any(s.entry_id == entry_id and (same_job(s.line.quote, words) or same_job(p.what, words)) for s in p.said)]
    exact = [p for p in alike if any(words in s.line.quote for s in p.said) or p.what.casefold() == words.casefold()]
    return exact or alike, len(alike) > 1 and not exact


def _in_full(ledger: promises.Ledger, promise: promises.Promise) -> frozenset[str]:
    """"Buy Lena a present" of a promise to Lena to buy a present: enough to know it by in another note."""
    return job_words(f"{ledger.people.name(promise.person)} {promise.what}")


def _boxed(session: Session, promise: promises.Promise, done: bool) -> dict[int, str]:
    """The one box in the notebook that names this promise of the person's in full and is not yet as `done` says: its
    note, and its words."""
    from tessellate.entry import task_lines
    from tessellate.repo import notes

    if promise.side != promises.MINE:
        return {}
    wanted = _in_full(promises.ledger(session), promise)
    found = [
        (entry.id, task["text"])
        for entry in notes.with_task_boxes(session, _BOXED)
        for task in task_lines.flat(task_lines.parse(entry.content or ""))
        if task["done"] != done and job_words(task["text"]) == wanted
    ]
    return dict(found) if len(found) == 1 else {}


def mark(session: Session, entry_id: int | None, words: str, done: bool = True, *, reminder_id: int | None = None) -> dict:
    """The job `words` of a note done, or open again, in every place that shows it. `reminder_id` is the reminder the
    tick came from, already changed. `{"done", "promises", "boxes", "plans", "reminders"}`: the ids of what followed."""
    found = _promises(session, entry_id, words, done)
    if reminder_id is not None:  # "ask Tom for the budget" ticked is not Tom's budget come
        found = [p for p in found if p.side == promises.MINE]
    return _follow(session, found, {(entry_id, words)}, done, reminder_id, words)


def of_promise(session: Session, promise: promises.Promise, done: bool) -> dict:
    """The same for a promise already in hand (`api/routes_promises.py`)."""
    return _follow(session, [promise], set(), done, None, promise.what)


def _follow(session: Session, found: list[promises.Promise], wordings: set[tuple[int | None, str]], done: bool, reminder_id: int | None, words: str) -> dict:
    from tessellate.entry import task_ticks

    out: dict = {"done": done, "promises": [], "boxes": [], "plans": [], "reminders": []}
    asked, boxes = dict(wordings), {}
    for promise in found:
        wordings |= {(s.entry_id, w) for s in promise.said for w in (s.line.quote, promise.what)}
        if _settle(session, promise, done):
            out["promises"].append(promise.id)
        boxes |= _boxed(session, promise, done)
    for note_id in sorted(({i for i, _ in wordings} | set(boxes)) - {None}):
        #: The box with the very words, then the one that names the job in full, before one in like words.
        said = [w for held in (asked.items(), boxes.items(), wordings) for i, w in held if i == note_id]
        if task_ticks.tick_task(session, note_id, said, done, same_job):
            out["boxes"].append(note_id)
        elif not found and _plan(session, note_id, words, done):
            out["plans"].append(note_id)
    if not done:
        _reopened(session, out["promises"])
    out["reminders"] = _remind(session, wordings, done, reminder_id)
    session.commit()
    return out


def _remind(session: Session, wordings: set[tuple[int | None, str]], done: bool, but: int | None) -> list[int]:
    """The job's one-off reminders, done or open again; `but` is the one the tick came from. Opened again, of several in the
    same words only the last comes back, and none where one is still open: last week's stays done."""
    notes = [i for i, _ in wordings if i is not None]
    named = [r for r in reminder_rows.one_offs(session, notes, done=not done) if r.id != but and _reminds(r, wordings)]
    if not done:
        still = {_same_words(r) for r in reminder_rows.one_offs(session, notes, done=False)}
        #: `one_offs` gives the soonest due first, so the last of each wording is kept.
        named = [r for r in {_same_words(r): r for r in named}.values() if _same_words(r) not in still]
    for reminder in named:
        reminder_rows.set_done(session, reminder, done)
    return [r.id for r in named]


def _same_words(reminder) -> tuple[int | None, str]:  # noqa: ANN001
    from tessellate.entry import task_lines

    return reminder.entry_id, task_lines.key(reminder.text or "")


def _settle(session: Session, promise: promises.Promise, done: bool) -> bool:
    """The promise's own mark, changed only when it is not already so."""
    if promise.closed == done:
        return False
    promises.set_state(session, promise, "done" if done else ("clear" if promise.settled_by == "you" else "open"))
    return True


def _reopened(session: Session, promise_ids: list[str]) -> None:
    """A closed promise lets go of the sentences after its end, whose marks closed it again once it was opened: their
    word is taken back too, as they come back with it."""
    for _ in range(len(rows.marks(session))):
        closed = [p for p in promises.ledger(session).promises if p.id in promise_ids and p.settled_by == "you"]
        if not closed:
            return
        promises.set_state(session, closed[0], "clear")


def _plan(session: Session, entry_id: int, words: str, done: bool) -> bool:
    """A plan that is no promise to anybody ("I want to repaint the shed") keeps the mark on its own sentence; a box
    keeps its own tick."""
    from tessellate.core import clock

    said = _open_words(session, entry_id)
    alike = [s for s in said if words in s] or [s for s in said if same_job(s, words)]
    #: The very words said twice are one plan; two sentences only like them could be two.
    keys = {promises.key_of(s) for s in alike}
    if len(keys) != 1:
        return False
    key = keys.pop()
    rows.mark(session, entry_id, key, "done", clock.utc()) if done else rows.unmark(session, entry_id, key)
    return True


def done_sentences(session: Session, entries: list) -> dict[int, list[str]]:
    """`{note id: its sentences marked done}`, for the notes that have one: what a card draws ticked. A tick box says so
    itself, and a mark whose sentence was rewritten marks nothing. Only a marked note is read."""
    marked = rows.done_keys(session, [e.id for e in entries])
    found = {e.id: [s for s in dict.fromkeys(_unboxed(e)) if promises.key_of(s) in marked[e.id]] for e in entries if e.id in marked}
    return {i: said for i, said in found.items() if said}


def done_in(session: Session, entry, known: dict[int, list[str]] | None = None) -> list[str]:  # noqa: ANN001
    """One note's of `done_sentences`, out of `known` when a list read them together."""
    return (done_sentences(session, [entry]) if known is None else known).get(entry.id, [])


def says(entry, sentence: str) -> bool:  # noqa: ANN001
    """Whether the note still says the sentence, outside its tick boxes."""
    return promises.key_of(sentence) in map(promises.key_of, _unboxed(entry))


def _open_words(session: Session, entry_id: int) -> list[str]:
    """A note's sentences that are no tick box; none of a private one."""
    entry = rows.note(session, entry_id)
    return _unboxed(entry) if entry is not None else []


def _unboxed(entry) -> list[str]:  # noqa: ANN001
    from tessellate.entry import task_lines

    if entry.is_private:
        return []
    text = entry.content or ""
    boxes = {t["text"] for t in task_lines.flat(task_lines.parse(text))}
    return [s for s in promises_read.sentences(text) if s not in boxes]


def _reminds(reminder, wordings: set[tuple[int | None, str]]) -> bool:  # noqa: ANN001
    """Whether a reminder is about the job: on its note in like words, or on no note in just its words."""
    text = reminder.text or ""
    if reminder.entry_id is None:
        return any(job_words(text) == job_words(w) for _, w in wordings)
    return any(i == reminder.entry_id and same_job(text, w) for i, w in wordings)


def of_reminder(session: Session, reminder) -> dict:  # noqa: ANN001
    """A one-off reminder done or opened again takes its job with it. A repeating one is never the end of a job."""
    if reminder.recurring not in (None, "", "none"):
        return {}
    return mark(session, reminder.entry_id, reminder.text or "", bool(reminder.done), reminder_id=reminder.id)
