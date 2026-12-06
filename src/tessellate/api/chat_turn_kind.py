"""A pet or person asked by pronoun, read by what the notes call them (L-chat-329).

"when did I last feed him" after "who is Biscuit": when no other note names
Biscuit, the notes about feeding call him "the dog", so the follow-on asks for
the dog rather than for a name only the lead note holds."""

from __future__ import annotations

import re

from tessellate.api.chat_request import _StreamRequest
from tessellate.repo import visible_notes

#: "Biscuit is my dog, a beagle": what the person or pet is, as the other notes call it.
_KIND_OF = r"\b{name} is (?:my|our) ((?:[a-z-]+ ){{0,2}}[a-z-]+)(?=[,.;!]|\s+(?:who|and|that|called|named)\b|$)"


def _person_frame(req: _StreamRequest) -> tuple[str, list[int]]:
    """The person the last few turns were about and the note that led, or nothing."""
    frame = next((t["frame"] for t in reversed((req.history or [])[-4:]) if isinstance(t.get("frame"), dict) and t["frame"].get("person")), {})
    return str(frame.get("person") or ""), [i for i in frame.get("note_ids") or [] if isinstance(i, int)][:1]


def _kind(req: _StreamRequest, person: str, ids: list[int]) -> str:
    """"dog" when the lead note says "<person> is my dog" and no other note names the person."""
    lead = visible_notes.by_ids(req.session, ids)
    found = re.search(_KIND_OF.format(name=re.escape(person)), lead[0].content or "", re.I) if lead else None
    if found is None or visible_notes.holding(req.session, person, limit=1, besides=ids):
        return ""
    return found.group(1).split()[-1].lower()


def person_by_kind(req: _StreamRequest, follow) -> None:  # noqa: ANN001
    """Rewrite a pronoun follow-on's name to its kind ("the dog") in place."""
    if follow is None or follow.kind != "pronoun" or follow.note_ids:
        return
    person, ids = _person_frame(req)
    if not person or not ids or not re.search(rf"\b{re.escape(person)}\b", follow.question):
        return
    kind = _kind(req, person, ids)
    if kind:
        follow.question = re.sub(rf"\b{re.escape(person)}\b", "the " + kind, follow.question, count=1)
