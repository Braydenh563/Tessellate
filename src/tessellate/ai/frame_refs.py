"""A follow-on about a reminder, goal or document acts on the one the last answer's frame named
(L-chat-932; the page echoes `refs`, L-chat-821).

"move it to Friday", "delete it", "rename it to X", "open it" right after an answer that used one reminder, goal or
document is the act on that thing, said in the words the acts already parse. `chat_request.take_up_offer`
swaps the sentence in for the question before a model or the composer is chosen, so both paths read the
same refs (CHAT_PLAN decision 75), and the usual Confirm card, consent and Undo apply: nothing runs here.

The acts find their target by its words, so the title is quoted whole (a "to" or a verb inside it is not
read as the act's) and a title two live items share asks which instead of picking one. Only the frame of
the answer just before is read, and a ref is looked up by a narrowed query (never `session.get`, which an
identity-map hit leaves un-narrowed): a locked or other space's item, a private document, a
frame that also led with a note or named several things are not acted on. Goals carry no workspace or
privacy of their own.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Goal, Reminder
from tessellate.core.database_models_more import Document

_IT = r"(?:it|that|this|that one|this one)"
_LEAD = r"^(?:please\s+)?"
_MOVE = re.compile(rf"{_LEAD}(?:move|snooze|push|reschedule|postpone|shift)\s+{_IT}\s+(?:(?:to|until|till|for|back to)\s+)?(?P<when>.+?)\s*[.!]?$", re.I)
_DELETE = re.compile(rf"{_LEAD}(?:delete|remove|cancel|bin|trash|get rid of)\s+{_IT}\s*[.!]?$", re.I)
_RENAME = re.compile(rf"{_LEAD}rename\s+{_IT}\s+(?:to|as|into)\s+[“\"]?(?P<new>.+?)[”\"]?\s*[.!]?$", re.I)
_OPEN = re.compile(rf"{_LEAD}(?:open|show)\s+{_IT}\s*[.!]?$", re.I)
_MODELS = {"reminder": Reminder, "goal": Goal, "document": Document}
#: What a locked row reads as (`SealedTitle`): never a name to act on.
_LOCKED = {"A private reminder", "Private document"}


def _ref(history: list[dict] | None) -> tuple[str, int]:
    """(kind, id) of the one thing the answer just before named, else ("", 0)."""
    frame = (history or [{}])[-1].get("frame") if history else None
    frame = frame if isinstance(frame, dict) else {}
    refs = frame.get("refs") or []
    if len(refs) != 1 or any(isinstance(i, int) for i in frame.get("note_ids") or []):
        return "", 0
    ref = refs[0] if isinstance(refs[0], dict) else {}
    return (ref["kind"], ref["id"]) if ref.get("kind") in _MODELS and type(ref.get("id")) is int else ("", 0)


def _name(row, kind: str) -> str:  # noqa: ANN001
    return " ".join(str(getattr(row, "text" if kind == "reminder" else "title", "") or "").split())


def _live(session: Session, kind: str, ref_id: int) -> tuple[str, int]:
    """(the thing's own words, how many live ones carry them), or ("", 0) when it is gone, locked, private
    or not this space's. The selects pass through the workspace and locked-space filters."""
    model = _MODELS[kind]
    row = session.scalars(select(model).where(model.id == ref_id)).first()
    if row is None or getattr(row, "deleted_at", None) is not None or getattr(row, "is_private", False):
        return "", 0
    name = _name(row, kind)
    if not name or name in _LOCKED:
        return "", 0
    column = {"reminder": Reminder.text, "goal": Goal.title, "document": Document.title}[kind]
    live = [_name(r, kind) for r in session.scalars(select(model).where(column == name)).all() if getattr(r, "deleted_at", None) is None]
    return name, max(live.count(name), 1)


def _is_list(session: Session, kind: str, ref_id: int) -> bool:
    return kind == "goal" and session.scalars(select(Goal.kind).where(Goal.id == ref_id)).first() == "list"


def _sentence(question: str, kind: str, name: str, is_list: bool = False) -> str | None:
    quoted = f"“{name}”"
    word = "list" if is_list else kind  # a list is a goal row of kind "list": its acts say "the list “X”", never "the X list" (a note's words)
    if found := _RENAME.match(question):
        return f"rename the {word} {quoted} to {found.group('new')}"
    if kind == "reminder" and (found := _MOVE.match(question)):
        return f"move the reminder {quoted} to {found.group('when')}"
    if _DELETE.match(question):
        return {"reminder": f"cancel the reminder {quoted}", "goal": f"delete the {name} goal", "document": f"delete the document {quoted}"}[kind] if not is_list else f"delete the list {quoted}"
    if _OPEN.match(question):
        return f"open the document {quoted}" if kind == "document" else "go to reminders" if kind == "reminder" else "go to goals"
    return None


def _reading(session: Session, question: str, history: list[dict] | None) -> tuple[str | None, str | None]:
    said = " ".join((question or "").split())
    kind, ref_id = _ref(history)
    name, count = _live(session, kind, ref_id) if kind and said else ("", 0)
    sentence = _sentence(said, kind, name, _is_list(session, kind, ref_id)) if name else None
    if sentence and count > 1:
        return None, f"More than one {kind} is called “{name}”. Which one do you mean? Say it again with the day it is set for or open it from its page."
    return sentence, None


def read(session: Session, question: str, history: list[dict] | None) -> str | None:
    """The sentence `question` stands for when it is an act on the one reminder, goal or document the
    last answer's frame named, else None."""
    return _reading(session, question, history)[0]


def ask(session: Session, question: str, history: list[dict] | None) -> str | None:
    """The line that asks which, when two live things share the framed one's title."""
    return _reading(session, question, history)[1]
