"""A follow-on about a reminder, goal or document acts on the one the last answer's frame named
(L-chat-932; the page echoes `refs`, L-chat-821).

"move it to Friday", "delete it", "open it" after an answer that used one reminder, goal or document
is the act on that thing, said in the words the acts already parse. `chat_request.take_up_offer` swaps
the sentence in for the question before a model or the composer is chosen, so both paths read the same
refs (CHAT_PLAN decision 75), and the usual Confirm card, consent and Undo apply: nothing runs here.
A frame that also led with a note, or named more than one thing, is not guessed at.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core.database import Goal, Reminder
from tessellate.core.database_models_more import Document

_IT = r"(?:it|that|this|that one|this one)"
_LEAD = r"^(?:please\s+)?"
_MOVE = re.compile(rf"{_LEAD}(?:move|snooze|push|reschedule|postpone|shift)\s+{_IT}\s+(?:(?:to|until|till|for|back to)\s+)?(?P<when>.+?)\s*[.!]?$", re.I)
_DELETE = re.compile(rf"{_LEAD}(?:delete|remove|cancel|bin|trash|get rid of)\s+{_IT}\s*[.!]?$", re.I)
_OPEN = re.compile(rf"{_LEAD}(?:open|show)\s+{_IT}\s*[.!]?$", re.I)
_MODELS = {"reminder": Reminder, "goal": Goal, "document": Document}


def _framed(history: list[dict] | None) -> dict:
    """The frame the last answer was sent with: a turn with none between keeps the one before it."""
    return next((t["frame"] for t in reversed((history or [])[-3:]) if isinstance((t or {}).get("frame"), dict)), {})


def _named(session: Session, kind: str, ref_id: int) -> str:
    """The live thing's own words (a reminder's text, a goal's or document's title), else ""."""
    row = session.get(_MODELS[kind], ref_id)
    if row is None or getattr(row, "deleted_at", None) is not None:
        return ""
    return " ".join(str(getattr(row, "text" if kind == "reminder" else "title", "") or "").split())


def _one(session: Session, history: list[dict] | None) -> tuple[str, str]:
    """(kind, name) of the one live thing the frame named, else ("", "")."""
    frame = _framed(history)
    refs = frame.get("refs") or []
    if len(refs) != 1 or any(isinstance(i, int) for i in frame.get("note_ids") or []):
        return "", ""
    ref = refs[0] if isinstance(refs[0], dict) else {}
    if ref.get("kind") not in _MODELS or type(ref.get("id")) is not int:
        return "", ""
    return ref["kind"], _named(session, ref["kind"], ref["id"])


def read(session: Session, question: str, history: list[dict] | None) -> str | None:
    """The sentence `question` stands for when it is an act on the one reminder, goal or document the
    frame named, else None."""
    said = " ".join((question or "").split())
    kind, name = _one(session, history) if said else ("", "")
    if not name:
        return None
    if kind == "reminder" and (found := _MOVE.match(said)):
        return f"move the reminder {name} to {found.group('when')}"
    if _DELETE.match(said):
        return {"reminder": f"cancel the reminder {name}", "goal": f"delete the {name} goal", "document": f"delete the document {name}"}[kind]
    if _OPEN.match(said) and kind != "goal":
        return "go to reminders" if kind == "reminder" else f"open the document {name}"
    return None
