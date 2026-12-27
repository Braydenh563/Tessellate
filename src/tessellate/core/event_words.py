"""What the activity log may say about a private item (INBOX 1727).

The log's `detail` is an ordinary column, so a private item's words must not
reach it: a title is replaced by a plain label as the row is written, and a
note's line that names a file, a clipped address or an old title says "a
private note". `entry/private_log.py` does the same to the lines written before
the item was private.
"""

from __future__ import annotations

import importlib

from sqlalchemy.orm import Session

from tessellate.core import question_seal, sealed_tags

#: INBOX 1727, L-general-448: the log's words for a private item, whose title is sealed; the payload goes.
PRIVATE_LABELS = {
    "board": "a private board",
    "document": "a private document",
    "reminder": "a private reminder",
    "conversation": "a private chat",
    "bookmark": "a private bookmark", "recording": "a private recording",
    "category": "a private category", "group": "a private group",
    "goal": "a private goal",
}
PRIVATE_NOTE_LABEL = "a private note"
#: How a line begins that says an item was made private or readable (`entry/sync_facts.switched`): when, and no words.
SWITCH = "private="
#: A note's log lines whose `detail` is words: a file's name, the address it was clipped from, its old title.
WORDED_NOTE_ACTIONS = ("attached", "detached", "renamed", "web_clipped")
WORDED_NOTE_LEADS = ("renamed [[", "a file from the other computer", "a file removed on the other computer")


def names_words(action: str, detail: str | None) -> bool:
    """Whether a note's log line holds words of the note rather than what was done to it."""
    return bool(detail) and (action in WORDED_NOTE_ACTIONS or detail.startswith(WORDED_NOTE_LEADS))


def kept(session: Session, action: str, entity_type: str, entity_id: int | None, detail, payload):  # noqa: ANN001, ANN202
    """`detail` and `payload` as the log may keep them for this row."""
    if entity_id is not None and entity_type in PRIVATE_LABELS and owner_private(session, entity_type, entity_id):
        if entity_type == "document" and (detail or "").startswith(SWITCH):  # sync compares when both copies were shut
            return detail, None
        #: A tick's own time is no word of the note's, and without it a private repeat never read as ticked.
        ticked = (payload or {}).get("ticked_from")
        return PRIVATE_LABELS[entity_type], {"ticked_from": ticked} if ticked else None
    if entity_id is not None and entity_type == "entry" and names_words(action, detail) and owner_private(session, entity_type, entity_id):
        detail = PRIVATE_NOTE_LABEL
    #: A map node's log line carries the note's title; imported here, as `private_map` sits above this layer.
    payload = importlib.import_module("tessellate.entry.private_map").kept_payload(session, entity_type, payload)
    return question_seal.of(session, action, detail[:500] if detail else detail), sealed_tags.sealed_in(session, entity_type, entity_id, payload)  # L-general-779; a label, not a copy of the input (L-general-483)


def run_name(session: Session, entity_type: str, entity_id: int, name: str) -> str:
    """A thing as a run's title names it: the run history is an ordinary table too (L-general-3094)."""
    return PRIVATE_LABELS[entity_type] if owner_private(session, entity_type, entity_id) else f"“{name}”"


def in_private_space(session: Session) -> bool:
    from tessellate.core import database

    return (session.info.get("workspace_id") or "default") in database._private_space_ids(session)  # noqa: SLF001


def owner_private(session: Session, entity_type: str, entity_id: int) -> bool:
    from tessellate.core.database import Bookmark, Category, Conversation, Document, Entry, Goal, NoteGroup, Recording, Reminder, Space, private_step_reminders

    model = {"board": Entry, "entry": Entry, "reminder": Reminder, "conversation": Conversation, "bookmark": Bookmark, "recording": Recording, "category": Category,
             "group": NoteGroup, "goal": Goal}.get(entity_type, Document)
    with session.no_autoflush:
        row = session.get(model, entity_id)
        if row is None:
            return False
        if getattr(row, "is_private", False):
            return True
        if entity_type == "reminder" and private_step_reminders(session, [entity_id]):  # a private goal's step
            return True
        if entity_type == "reminder" and row.entry_id is not None:  # a private note's reminder is its words
            entry = session.get(Entry, row.entry_id)
            if entry is not None and entry.is_private:
                return True
        space = session.get(Space, row.workspace_id or ("" if entity_type == "goal" else session.info.get("workspace_id") or "default"))
        return bool(space is not None and space.is_private)
