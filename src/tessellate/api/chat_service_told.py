"""What Chat says to a message that tells it something and asks nothing (L-chat-8501, L-chat-8502).

A fact that changes an older note names that note and offers to update it, or to save a new one linked to it; two facts
are offered as two notes (`ai/told_facts.py`). Nothing else is searched for: an entry about the day is met in kind and
offered as a note. The yes that keeps it is `ai/composer_offers.py`'s."""

from __future__ import annotations

from tessellate.ai import activity, acts, composer, composer_frame, composer_smalltalk, open_jobs, told_done, told_facts, told_halves, told_need, told_off, told_undone
from tessellate.core import deps
from tessellate.core.config import user_now


def unlisted_events(req) -> list[dict] | None:  # noqa: ANN001
    """A thing done that no open job is about, said before the notes are searched for its words; one that changes what a
    note says ("the boiler is fixed") is `events`' to answer."""
    said = req.question or ""
    now = user_now(deps.get_config())
    if not told_done.ends_a_job(said) or any(c.note_id for c in told_facts.changes(req.session, said, now.replace(tzinfo=None))):
        return None
    if activity.read(said, now.date()):
        return None  # "stuff done today" asks for the day's list, whatever word it ends on
    came = all(d.verb == told_done.ARRIVE for d in told_done.deeds(said))
    return _offered(told_done.ARRIVED if came else told_done.NONE_OPEN, [told_done.SAVE])


def events(req, voice: str, seed: str) -> list[dict] | None:  # noqa: ANN001
    """This turn's answer when the message only tells something, else None."""
    said = req.question or ""
    now = user_now(deps.get_config())
    found = told_facts.changes(req.session, said, now.replace(tzinfo=None))
    changed = any(change.note_id for change in found)
    entry = composer_smalltalk.entry(said)
    if not changed and entry != "long" and not ((found or entry) and acts.parse(said, now, req.history) is None):
        return None  # nothing told, or something the act readers do ("finished the report today")
    if changed or len(found) > 1:
        return _offered(*told_facts.offer(found))
    text = composer.statement(said, voice=voice, seed=seed)["text"]
    return _offered(text, [told_done.SAVE])


def done_events(req) -> list[dict] | None:  # noqa: ANN001
    """This turn's answer when the message says a job of theirs is done, with a model or none: "Mark it done?"."""
    said = req.question or ""
    denial = told_undone.read(said)
    if denial is None and (promise := told_need.promised(req.session, said, user_now(deps.get_config()), _title)):
        return _offered(promise, [told_done.SAVE] if promise.endswith("?") else [])
    if part := told_undone.part_done(req.session, said, _title):
        return _offered(part, [])
    if (off := told_off.read(said)) and (jobs := told_off.jobs(req.session, off, _title)):
        return _offered(*told_off.offer(jobs, off))
    if offered := _done_now(req.session, said):
        return offered
    if denial:
        return _denied_events(req, denial)
    if told_done.ends_a_job(said) and (near := told_done.left_out(req.session, said, _title)):
        if len(near) > 1:
            return _offered(*told_done.offer(near, False, said))
        chip = f"Tick off {near[0]['text'].strip().rstrip('.')}"
        return _offered(f"{told_done.named(near[0])} is still open, but that is more than you said, so nothing is ticked.", [chip])
    if told_done.ends_a_job(said) and (jobs := told_done.matches(req.session, said, _title, done=True)[0]):
        return _offered(told_done.already(jobs), [])
    return None


def _done_now(session, said: str) -> list[dict] | None:  # noqa: ANN001
    """What is offered for the open jobs a message says are done."""
    jobs, clear = told_done.matches(session, said, _title)
    if halves := told_halves.split(session, said, _title):
        #: The line two jobs share is no job of this message's; another of just these words still is.
        jobs = [j for j in jobs if not any(j == h or open_jobs.same_place(j, h) for h, _ in halves)]
        if not jobs:
            return _offered(*told_halves.offer(*halves[0]))
    if not jobs:
        return None
    text, chips = told_done.offer(jobs, clear, said)
    asked = told_done.split_question(said)[1]
    return _offered(text, [*chips[:told_done.MOST - 1], asked] if asked else chips)


def _denied_events(req, denial: told_undone.Denial) -> list[dict] | None:  # noqa: ANN001
    """A job told as not done: one that is open stands, and one marked done is opened again after a yes."""
    if waits := told_undone.not_yet(req.session, denial, _title):
        return _offered(*told_undone.still_open(waits))
    jobs = told_undone.reopened(req.session, denial, req.history, _title)
    if not jobs:
        said = told_need.nothing_ticked(denial.deed, denial.verb) if denial.order else None
        return _offered(said, ["Remind me"] if said.endswith("?") else []) if said else None
    return _offered(*told_undone.offer(jobs))


def _title(note) -> str:  # noqa: ANN001
    return composer_frame.note_title(note.content or "", size=48)


def _offered(text: str, chips: list[str]) -> list[dict]:
    #: An empty list of chips is sent as one, so no unrelated question is put under it.
    return [{"type": "answer", "delta": text}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": chips}}]
