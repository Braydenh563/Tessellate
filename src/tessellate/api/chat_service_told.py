"""What Chat says to a message that tells it something and asks nothing (L-chat-8501, L-chat-8502).

A fact that changes an older note names that note and offers to update it, or to save a new one linked to it; two facts
are offered as two notes (`ai/told_facts.py`). Nothing else is searched for: an entry about the day is met in kind and
offered as a note. The yes that keeps it is `ai/composer_offers.py`'s."""

from __future__ import annotations

from tessellate.ai import acts, composer, composer_smalltalk, told_facts
from tessellate.core import deps
from tessellate.core.config import user_now

#: The button under "Save it as a note?": pressed, it is the sentence a typed yes stands for.
SAVE_CHIP = "Save it as a note"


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
    return _offered(text, [SAVE_CHIP])


def _offered(text: str, chips: list[str]) -> list[dict]:
    #: An empty list of chips is sent as one, so no unrelated question is put under it.
    return [{"type": "answer", "delta": text}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": chips}}]
