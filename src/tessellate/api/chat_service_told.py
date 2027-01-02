"""What Chat says to a message that tells it something and asks nothing (L-chat-8501, L-chat-8502).

A fact that changes an older note names that note and offers to update it, or to save a new one linked to it; two facts
are offered as two notes (`ai/told_facts.py`). Nothing else is searched for: an entry about the day is met in kind and
offered as a note. The yes that keeps it is `ai/composer_offers.py`'s."""

from __future__ import annotations

from tessellate.ai import activity, acts, composer, composer_frame, composer_smalltalk, told_done, told_facts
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
    return _offered(told_done.NONE_OPEN, [told_done.SAVE])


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
    jobs, clear = told_done.matches(req.session, said, _title)
    if jobs:
        return _offered(*told_done.offer(jobs, clear, said))
    if waits := told_done.not_yet(req.session, said, _title):
        return _offered(*told_done.still_open(waits))
    if told_done.ends_a_job(said) and (jobs := told_done.matches(req.session, said, _title, done=True)[0]):
        return _offered(told_done.already(jobs), [])
    return None


def _title(note) -> str:  # noqa: ANN001
    return composer_frame.note_title(note.content or "", size=48)


def _offered(text: str, chips: list[str]) -> list[dict]:
    #: An empty list of chips is sent as one, so no unrelated question is put under it.
    return [{"type": "answer", "delta": text}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": chips}}]
