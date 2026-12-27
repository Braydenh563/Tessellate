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

A done act writes what it made or changed into the turn's frame (`made`, L-chat-944): a note id, or a
reminder, goal or document ref, read off the steps that ran and their undo. `framed_note` reads a framed
note back and `note_it` writes the next act's "it" as that id; the caller reads the id again first.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import String, func, select
from sqlalchemy.orm import Session

from tessellate.core.request_words import IT
from tessellate.core.database import Goal, Reminder
from tessellate.core.database_models_more import Document

_LEAD = r"^(?:please\s+)?"
_MOVE = re.compile(rf"{_LEAD}(?:move|snooze|push|reschedule|postpone|shift)\s+{IT}\s+(?:(?:to|until|till|for|back to)\s+)?(?P<when>.+?)\s*[.!]?$", re.I)
_DELETE = re.compile(rf"{_LEAD}(?:delete|remove|cancel|bin|trash|get rid of)\s+{IT}\s*[.!]?$", re.I)
_RENAME = re.compile(rf"{_LEAD}rename\s+{IT}\s+(?:to|as|into)\s+[“\"]?(?P<new>.+?)[”\"]?\s*[.!]?$", re.I)
_OPEN = re.compile(rf"{_LEAD}(?:open|show)\s+{IT}\s*[.!]?$", re.I)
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
    column = {"reminder": Reminder.text, "goal": func.opened(Goal.title, type_=String), "document": Document.title}[kind]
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


# --- what a done act made, and "it" for a note (L-chat-944) -----------------------------------------

#: A step that bins is the undo of a making; as the act itself it leaves nothing to point at.
_BINS = re.compile(r"^(?:delete|bin|remove)_")
_REF_KEYS = {"reminder_id": "reminder", "goal_id": "goal", "document_id": "document"}
#: The words that stand for the note just made. An act reads none of them as a note in chat ("tag it home"
#: asked which note, "open that note" searched for a note titled "note"), so each is tried as "note <id>".
_NOTE_IT = re.compile(r"\b(?:it|that one|this one|that note|this note|the note|that|this)\b", re.I)


def _named(arguments: dict, notes: list[int], refs: list[dict]) -> None:
    ids = [arguments.get("note_id"), *(arguments.get("note_ids") or [])] if isinstance(arguments.get("note_ids") or [], list) else [arguments.get("note_id")]
    notes.extend(i for i in ids if type(i) is int and i not in notes)
    for key, kind in _REF_KEYS.items():
        if type(arguments.get(key)) is int and {"kind": kind, "id": arguments[key]} not in refs:
            refs.append({"kind": kind, "id": arguments[key]})


def made(steps: list[dict] | None, undo: list[dict] | None) -> dict:
    """What a done act made or changed, as a turn frame's `note_ids` and `refs`: the things its steps
    name, and the thing its undo would bin (a making names its id only there). {} for an act that binned
    its thing or touched none."""
    notes: list[int] = []
    refs: list[dict] = []
    for step in steps or []:
        if isinstance(step, dict) and not _BINS.match(str(step.get("name") or "")):
            _named(step.get("arguments") or {}, notes, refs)
    for step in undo or []:
        if isinstance(step, dict) and _BINS.match(str(step.get("name") or "")):
            _named(step.get("arguments") or {}, notes, refs)
    return {"note_ids": notes[:5], "refs": refs[:5]} if notes or refs else {}


def framed_note(history: list[dict] | None) -> int | None:
    """The one note the turn just before made or changed, when its frame holds that and nothing else."""
    frame = history[-1].get("frame") if history else None
    frame = frame if isinstance(frame, dict) else {}
    ids = frame.get("note_ids") or []
    return ids[0] if len(ids) == 1 and type(ids[0]) is int and not frame.get("refs") else None


#: The acts "it" may mean the lead note of an answer that used several: the Confirm card names the note first.
_ON_LEAD = re.compile(rf"{_LEAD}(?:delete|bin|trash|remove|get rid of|pin|unpin|tag|archive)\b", re.I)


def _lead_note(question: str, history: list[dict] | None) -> int | None:
    """The note the last answer led with, for "delete it" after an answer read from several notes that listed none."""
    frame = (history[-1] or {}).get("frame") if history else None
    ids = frame.get("note_ids") or [] if isinstance(frame, dict) and not frame.get("refs") and not frame.get("items") else []
    return ids[0] if ids and type(ids[0]) is int and _ON_LEAD.match((question or "").strip()) else None


def note_it(question: str, note_id: int | None, now: datetime) -> str | None:
    """The act with "it" written as "note <id>", when `question` is an act on "it"; None for a question, or
    a sentence that is an act of its own ("remember that the plumber is late")."""
    from tessellate.ai import commands

    said = " ".join((question or "").split())
    read = commands.read(said, now) if said and note_id is not None else None
    if note_id is None or (read and not read.get("these")):
        return None
    for word in _NOTE_IT.finditer(said):
        sentence = f"{said[:word.start()]}note {note_id}{said[word.end():]}"
        if (commands.read(sentence, now) or {}).get("note_id") == note_id:
            return sentence
    return None


def note_act(session: Session, question: str, history: list[dict] | None, attached: list[int] | None, now: datetime) -> str | None:
    """"Tag it home" right after the chat made or changed one note: the act on that note by the id in the
    turn's frame, not a search for its title and not "which note?". The id is client input, read again
    here, so a binned, private or locked note is never reached. With one note attached, "it" is that note
    (L-chat-960); with several attached, the turn is left as it was."""
    from tessellate.repo import visible_notes

    from tessellate.ai import commands

    note_id = attached[0] if len(attached or []) == 1 else None if attached else framed_note(history) or _lead_note(question, history)
    sentence = note_it(question, note_id, now.replace(tzinfo=None))
    if sentence and attached and (commands.read(sentence, now.replace(tzinfo=None)) or {}).get("intent") == "summarise":
        #: A summary of the note attached or open is the digest's own reading, after an answer too (L228, L-chat-982):
        #: as an act by id it read the note out whole. "it" is said "this" so the turn's own follow-on leaves it alone.
        return re.sub(r"\bit\b", "this", question.strip(), count=1, flags=re.I) if re.search(r"\bit\b", question, re.I) else None
    return sentence if sentence and visible_notes.by_ids(session, [note_id]) else None


def names_note(question: str, now: datetime) -> bool:
    """Whether `question` is an act on a note it names by id ("tag note 2 home"): its subject is that note,
    whatever is attached to the turn."""
    from tessellate.ai import commands

    return type((commands.read(" ".join((question or "").split()), now.replace(tzinfo=None)) or {}).get("note_id")) is int
