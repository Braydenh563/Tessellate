"""The harness reads back every write before the model sees its result
(AGENT_SKILLS_REFORM Phase E, decision 4).

`contracts.py` re-reads the rows for the note, tag, category and reminder
tools. The document, board, map and skill tools returned a label and were
believed: a `create_document` whose row never landed, or a board item that
was not where the result said, read as done to the model and so to the
person. This module holds a verifier for each of those, and `check` runs the
contract's postconditions and these together, so `execute_tool` has one door.

`tests/test_tool_verifiers.py` fails on a tool in `WRITE_TOOLS` that has
neither, so a new write tool cannot ship unchecked.

Same rule as the contracts: a verifier that cannot run (a stub session in a
test) is skipped, never failed, because a fault in the checker must not cost
the person the write. Only models and config are imported here, never the
tool modules or the routes, so this file adds no edge to the import graph's
lazy cycle (`tests/test_complexity.py`).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import chat_view, deps
from tessellate.core.database import (
    Conversation,
    Goal,
    GoalItem,
    Document,
    Entry,
    Reminder,
    EntryLink,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
)
from tessellate.core.database_models_more import AuditLog

from tessellate.entry.manager_text import extract_title

from .contracts import CONTRACTS, _loggable, postcondition

_log = logging.getLogger("tessellate.tools")

Verifier = Callable[[Session, dict, dict], "str | None"]

#: Board items live in three tables; a tool names which by `kind`.
_ITEM_MODELS = {"card": WhiteboardNode, "object": WhiteboardObject, "shape": WhiteboardSketch}

#: How far a moved item may sit from where the result said, in board units.
#: The handler rounds the reported position, so an exact match would fail
#: every move to a fractional coordinate.
MOVE_TOLERANCE = 1.0


def _row(session: Session, model, row_id) -> object | None:
    try:
        return session.get(model, int(row_id))
    except (TypeError, ValueError):
        return None


def _live(session: Session, model, row_id) -> object | None:
    """`_row`, but one in the bin is not there."""
    row = _row(session, model, row_id)
    return row if row is not None and row.deleted_at is None else None


def _missing(session: Session, model, ids, what: str) -> str | None:
    """The first id in `ids` with no row, said as one clause, or None."""
    for row_id in ids:
        if _row(session, model, row_id) is None:
            return f"{what} {row_id} is not there"
    return None


def _document_created(session: Session, args: dict, result: dict) -> str | None:
    document = _row(session, Document, result.get("id"))
    if document is None:
        return f"no document with id {result.get('id')} was saved"
    if str(args.get("title") or "").strip()[:200] != document.title:
        return f"document {document.id} is titled {document.title!r}, not the title asked for"
    return None


def _document_deleted(session: Session, args: dict, result: dict) -> str | None:
    document = _row(session, Document, args.get("document_id"))
    if document is not None and document.deleted_at is None:
        return f"document {args.get('document_id')} is still there"
    return None


def _reminder_binned(session: Session, args: dict, result: dict) -> str | None:
    reminder = _row(session, Reminder, args.get("reminder_id"))
    if reminder is not None and reminder.deleted_at is None:
        return f"reminder {args.get('reminder_id')} is still there"
    return None


def _document_edited(session: Session, args: dict, result: dict) -> str | None:
    """The text saved is the text the call (or its narrowed press) sent."""
    document = _row(session, Document, result.get("id") or args.get("document_id"))
    if document is None:
        return f"no document with id {args.get('document_id')}"
    if result.get("changed") and document.content != str(args.get("content") or ""):
        return f"document {document.id} does not hold the text the edit sent"
    return None


def _card_placed(session: Session, args: dict, result: dict) -> str | None:
    card = _row(session, WhiteboardNode, result.get("card_id"))
    if card is None:
        return f"card {result.get('card_id')} is not on any board"
    if card.entry_id != result.get("note_id"):
        return f"card {card.id} shows note {card.entry_id}, not note {result.get('note_id')}"
    return None


def _link_drawn(session: Session, args: dict, result: dict) -> str | None:
    return _missing(session, WhiteboardSketch, [result.get("link_id")], "link")


def _diagram_placed(session: Session, args: dict, result: dict) -> str | None:
    ids = [card.get("card_id") for card in result.get("cards") or [] if isinstance(card, dict)]
    if not ids:
        return "the diagram placed no cards"
    return _missing(session, WhiteboardNode, ids, "card")


def _mindmap_created(session: Session, args: dict, result: dict) -> str | None:
    if _row(session, Entry, result.get("board_id")) is None:
        return f"map {result.get('board_id')} was not saved"
    if result.get("root_id") is None:
        return None  # a plain board (kind "board") starts with nothing on it
    root = _row(session, WhiteboardObject, result.get("root_id"))
    if root is None or root.board_id != result.get("board_id"):
        return f"the map's root topic {result.get('root_id')} is not on it"
    return None


def _map_from_note_made(session: Session, args: dict, result: dict) -> str | None:
    if _row(session, Entry, result.get("board_id")) is None:
        return f"map {result.get('board_id')} was not saved"
    on = session.scalar(select(func.count()).select_from(WhiteboardObject).where(WhiteboardObject.board_id == result.get("board_id"))) or 0
    if on != result.get("nodes"):
        return f"the map holds {on} topics, not the {result.get('nodes')} it reported"
    return None


def _map_node_added(session: Session, args: dict, result: dict) -> str | None:
    node = _row(session, WhiteboardObject, result.get("node_id"))
    if node is None or node.board_id != result.get("board_id"):
        return f"node {result.get('node_id')} is not on map {result.get('board_id')}"
    return None


def _item(session: Session, result: dict) -> object | None:
    model = _ITEM_MODELS.get(str(result.get("kind") or ""))
    return _row(session, model, result.get("item_id")) if model is not None else None


def _item_present(session: Session, args: dict, result: dict) -> str | None:
    if _item(session, result) is None:
        return f"{result.get('kind') or 'item'} {result.get('item_id')} is not on the board"
    return None


def _item_moved(session: Session, args: dict, result: dict) -> str | None:
    row = _item(session, result)
    if row is None:
        return f"{result.get('kind')} {result.get('item_id')} is not on the board"
    if result.get("kind") == "shape":
        # A shape's position is its path's corner, which only the board code
        # computes; that it is still there is what can be checked from here.
        return None
    try:
        far = max(abs(row.x - float(args["x"])), abs(row.y - float(args["y"])))
    except (KeyError, TypeError, ValueError):
        return None
    if far > MOVE_TOLERANCE:
        return f"{result.get('kind')} {row.id} is at {round(row.x)}, {round(row.y)}"
    return None


def _item_removed(session: Session, args: dict, result: dict) -> str | None:
    if _item(session, result) is not None:
        return f"{result.get('kind')} {result.get('item_id')} is still on the board"
    return None


def _library_placed(session: Session, args: dict, result: dict) -> str | None:
    sketches = list(result.get("sketch_ids") or [])
    objects = list(result.get("object_ids") or [])
    if not sketches and not objects:
        return "nothing was placed"
    return _missing(session, WhiteboardSketch, sketches, "shape") or _missing(
        session, WhiteboardObject, objects, "object"
    )


def _links_audited(session: Session, args: dict, result: dict) -> str | None:
    updated = result.get("updated")
    if not isinstance(updated, int) or updated < 0:
        return "it did not say how many link reasons it rewrote"
    total = session.scalar(select(func.count()).select_from(EntryLink)) or 0
    if updated > total:
        return f"it claims {updated} rewrites and the notebook has {total} links"
    return None


def _links_restored(session: Session, args: dict, result: dict) -> str | None:
    restored = result.get("restored")
    row = session.get(AuditLog, int(args.get("log_id") or 0))
    held = len((row.payload or {}).get("links") or []) if row is not None and row.action == "audited" else 0
    if not isinstance(restored, int) or restored < 0 or restored > held:
        return f"it claims {restored} put back and that audit held {held}"
    return None


def _learned_checked(session: Session, args: dict, result: dict) -> str | None:
    from tessellate.ai import learned_audit_run

    retired = result.get("retired")
    if not isinstance(retired, int) or retired < 0:
        return "it did not say how many learned things it retired"
    kept = learned_audit_run.last_run(session)
    if retired and (kept["run"] != result.get("run") or len(kept["retired"]) != retired):
        return f"it claims {retired} retired and the learned list shows {len(kept['retired'])}"
    return None


def _skill_names() -> set[str]:
    stored = deps.get_config().get_preference("skills", []) or []
    return {str(skill.get("name")) for skill in stored if isinstance(skill, dict)}


def _skill_saved(session: Session, args: dict, result: dict) -> str | None:
    if str(result.get("name")) not in _skill_names():
        return f"no saved skill is called {result.get('name')!r}"
    return None


def _skill_deleted(session: Session, args: dict, result: dict) -> str | None:
    if str(result.get("name")) in _skill_names():
        return f"the skill {result.get('name')!r} is still saved"
    return None


def _archive_state(session: Session, args: dict, result: dict) -> str | None:
    """Each id the call says it moved is there and on the side it names."""
    wanted = bool(result.get("now_archived", True))
    for note_id in result.get("archived") or []:
        entry = _row(session, Entry, note_id)
        if entry is None:
            return f"note {note_id} is not there"
        if bool(entry.archived_at) != wanted:
            return f"note {note_id} is {'not in' if wanted else 'still in'} the Archive"
    return None


def _names_kept(args: dict, result: dict) -> str | None:
    """An other name given is among theirs, and one taken off is not."""
    from tessellate.entry.people_names import folded

    has = folded(args.get("name")) in {folded(n) for n in result["also_called"]}
    wrong = {"nickname": not has, "unnickname": has}.get(str(args.get("action")), False)
    return f"“{args.get('name')}” {'is still' if has else 'is not'} one of their names" if wrong else None


def _contacts_edited(session: Session, args: dict, result: dict) -> str | None:
    """The contact it names is there (or gone, for a take-back), and a logged line is on it."""
    from tessellate.core.database import Contact, ContactInteraction

    if "also_called" in result:
        return _names_kept(args, result)
    taken = str(args.get("action")) in ("delete", "unlog")
    contact = _live(session, Contact, result.get("id"))
    if str(args.get("action")) == "delete":
        return None if contact is None else f"contact {result.get('id')} is still there"
    if contact is None:
        return f"contact {result.get('id')} is not there"
    if result.get("interaction") is not None:
        there = _row(session, ContactInteraction, result["interaction"]) is not None
        return None if there != taken else f"the log line {result['interaction']} {'is still there' if taken else 'is not there'}"
    return None


def _chats_edited(session: Session, args: dict, result: dict) -> str | None:
    """The sort or grouping it names is the stored view, or the chat it names has the title, pin or folder it says."""
    if isinstance(result.get("view"), dict):
        stored = chat_view.read(deps.get_config())
        return None if all(stored.get(k) == v for k, v in result["view"].items()) else "the chat list is not in the view it says"
    chat = _row(session, Conversation, result.get("id"))
    if chat is None:
        return f"chat {result.get('id')} is not there"
    for key, got in (("title", chat.title), ("pinned", chat.pinned), ("folder", chat.folder or "")):
        if key in result and result[key] != got:
            return f"chat {chat.id} has {key} {got!r}, not {result[key]!r}"
    return None


def _goals_edited(session: Session, args: dict, result: dict) -> str | None:
    """The goal it names is there (or gone, for a delete), with the tick or finish it says."""
    goal = _live(session, Goal, result.get("id"))
    if result.get("deleted"):
        return f"goal {result.get('id')} is still there" if goal is not None else None
    if goal is None:
        return f"goal {result.get('id')} is not there"
    if "item" in result:
        item = _row(session, GoalItem, result["item"])
        if item is None or (item.done_at is not None) != bool(result.get("done")):
            return f"line {result['item']} is not {'ticked' if result.get('done') else 'unticked'}"
    elif "done" in result and (goal.done_at is not None) != bool(result["done"]):
        return f"goal {goal.id} is not {'finished' if result['done'] else 'open'}"
    return None


def _tasks_edited(session: Session, args: dict, result: dict) -> str | None:
    """The note's text now shows the task as the action says: there or gone, ticked or not, parked or not."""
    from tessellate.entry import manager_text, task_lines

    entry = session.get(Entry, int(args.get("note_id") or 0))
    if entry is None:
        return f"note {args.get('note_id')} is not there"
    tasks = list(task_lines.flat(task_lines.parse(manager_text.readable_content(entry))))
    mine = [t for t in tasks if t["text"] == result.get("task")]
    if result.get("action") == "delete":
        return f"the task “{str(result.get('task'))[:40]}” is still in note {entry.id}" if mine else None
    if not mine:
        return f"the task “{str(result.get('task'))[:40]}” is not in note {entry.id}"
    want = {"tick": ("done", True), "untick": ("done", False), "park": ("someday", True), "unpark": ("someday", False)}.get(str(result.get("action")))
    if want and not any(t[want[0]] == want[1] for t in mine):
        return f"the task “{mine[0]['text'][:40]}” is not {result.get('action')}ed"
    level = str(args.get("priority") or "").lower()
    if result.get("action") == "priority" and not any(t["priority"] == level for t in mine):
        return f"the task “{mine[0]['text'][:40]}” is not {level} priority"
    return None


#: The write tools `contracts.py` does not cover, each with the read that
#: proves its result. A tool in both would be checked twice; the lint keeps
#: the two tables apart.
def _board_renamed(session: Session, args: dict, result: dict) -> str | None:
    """The board's own heading is the title the result says."""
    board = _row(session, Entry, result.get("board_id"))
    if board is None or not board.is_board:
        return f"board {result.get('board_id')} is not there"
    if (extract_title(board.content or "") or "") != str(result.get("title") or ""):
        return f"board {board.id} is titled {extract_title(board.content or '')!r}, not {result.get('title')!r}"
    return None


def _board_duplicated(session: Session, args: dict, result: dict) -> str | None:
    """The copy is a board with the title the result says, and the original is still there."""
    copy = _row(session, Entry, result.get("board_id"))
    if copy is None or not copy.is_board:
        return f"the copy, board {result.get('board_id')}, is not there"
    if (extract_title(copy.content or "") or "") != str(result.get("title") or ""):
        return f"the copy is titled {extract_title(copy.content or '')!r}, not {result.get('title')!r}"
    if _row(session, Entry, result.get("copied_from")) is None:
        return f"the original board {result.get('copied_from')} is gone"
    return None


def _note_exported(session: Session, args: dict, result: dict) -> str | None:
    """The file it names is on disk with the byte count it says."""
    try:
        size = Path(str(result.get("path") or "")).stat().st_size
    except OSError:
        return f"no file was saved at {result.get('path')!r}"
    if size != result.get("bytes"):
        return f"the saved file holds {size} bytes, not the {result.get('bytes')} it says"
    return None


def _setting_changed(session: Session, args: dict, result: dict) -> str | None:
    """The preference it names holds the value it says; a device setting writes nothing here and is handed to the page."""
    if isinstance(result.get("client"), dict) or not result.get("preference"):
        return None
    stored = deps.get_config().get_preference(result["preference"])
    value = result.get("value")
    if stored != value and not (isinstance(value, bool) and bool(stored) == value):
        return f"the setting {result.get('setting')!r} holds {stored!r}, not {value!r}"
    return None


VERIFIERS: dict[str, Verifier] = {
    "create_document": _document_created,
    "edit_document": _document_edited,
    "delete_document": _document_deleted,
    "add_whiteboard_card": _card_placed,
    "add_whiteboard_link": _link_drawn,
    "link_map_nodes": _link_drawn,
    "generate_diagram": _diagram_placed,
    "create_mindmap": _mindmap_created,
    "map_from_note": _map_from_note_made,
    "add_map_node": _map_node_added,
    "move_board_item": _item_moved,
    "edit_board_item": _item_present,
    "add_board_shape": _item_present,
    "restore_board_item": _item_present,
    "delete_board_item": _item_removed,
    "place_library_item": _library_placed,
    "audit_link_reasons": _links_audited,
    "restore_link_reasons": _links_restored,
    "check_learned": _learned_checked,
    "archive_note": _archive_state,
    "edit_chats": _chats_edited,
    "edit_contacts": _contacts_edited,
    "edit_goals": _goals_edited,
    "edit_tasks": _tasks_edited,
    "save_skill": _skill_saved,
    "delete_skill": _skill_deleted,
    "rename_board": _board_renamed,
    "duplicate_board": _board_duplicated,
    "export_note": _note_exported,
    "export_notes": _note_exported,
    "delete_reminder": _reminder_binned,
    "set_setting": _setting_changed,
}


def has_verifier(name: str) -> bool:
    """True when the harness reads back what `name` claims to have written."""
    return name in VERIFIERS or bool(CONTRACTS.get(name, ((), ()))[1])


def check(session: Session, name: str, args: dict, result: dict) -> str | None:
    """What the call claimed and the notebook does not show, or None.

    The contracts first (they carry the note tools' wording), then this
    module's own; the sentence has the same shape either way, so the model
    reads one kind of refusal.
    """
    broken = postcondition(session, name, args, result)
    if broken or name not in VERIFIERS:
        return broken
    try:
        problem = VERIFIERS[name](session, args, result)
    except Exception:  # noqa: BLE001  # a checker's fault is not the call's
        _log.debug("verifier of %s skipped", _loggable(name), exc_info=True)
        return None
    if problem:
        return f"{name} did not take effect: {problem}. Say so rather than claim it."
    return None

