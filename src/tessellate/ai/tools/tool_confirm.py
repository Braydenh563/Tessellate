"""The sentence on a Confirm card: what will change, naming its target.

Consent must name its object (L-chat-508): "Delete category" let a model
steered by a note's text swap the category behind a yes. Every tool that
parks for a confirm has a sentence here built from its arguments (the note's
title, the category, tag, setting and new value), and
`tests/test_confirm_label_names_target.py` fails for one that does not.
"""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

import tessellate.ai.tools._common as _common
from tessellate.ai import reminder_detail
from tessellate.ai.tools.tool_read import _named
from tessellate.core.database import Document, Entry, Reminder, WhiteboardNode, WhiteboardObject
from tessellate.entry.manager_text import extract_title

#: A quoted argument is cut here: a card is one line, and a planted value
#: must not push the verb off it.
_SHOWN = 60

#: What a sentence says where the call named no id to act on ("note #?"). A private-use mark while the sentence is built,
#: so `confirm_resolves` can tell a missing target from a "?" in the person's own text; shown as "?".
_NONE = "\ue000"


def _q(value: object, fallback: str = "?") -> str:
    text = " ".join(str(value if value not in (None, "") else fallback).split())
    return f"“{text[:_SHOWN]}{'…' if len(text) > _SHOWN else ''}”"


def _ids(a: dict, one: str, many: str) -> list:
    return list(a.get(many) or []) or ([a[one]] if a.get(one) is not None else [])


#: A card names this many notes and counts the rest.
_NAMED = 3
#: Where `_sentence` leaves the titles it could read, by (kind, id): nobody can look up "#2" (audit 2026-12-22 a1).
_TITLES = "__titles"


def _thing(a: dict, kind: str, item: object) -> str:
    """One note, document or reminder as a person knows it; its number when its title cannot be read."""
    title = (a.get(_TITLES) or {}).get((kind, str(item)))
    if not title:
        return f"{kind} #{_NONE if item is None else item}"
    return title if kind == "note" else f"the {kind} {title}"


def _which_board(a: dict) -> str:
    """A board a call names by its title, else by id."""
    return f"the board {_q(a['board'])}" if a.get("board") else _thing(a, "board", a.get("board_id"))


def _several(a: dict, ids: list) -> str:
    if not any(("note", str(i)) in (a.get(_TITLES) or {}) for i in ids[:_NAMED]):
        return f"{len(ids)} notes (#{', #'.join(str(i) for i in ids[:6])})"
    said = [_thing(a, "note", i) for i in ids[:_NAMED]]
    more = len(ids) - len(said)
    last = f"{more} more note{'' if more == 1 else 's'}" if more else said.pop()
    return f"{', '.join(said)} and {last}"


def _notes(a: dict, note: str | None) -> str:
    ids = _ids(a, "note_id", "note_ids")
    if len(ids) > 1:
        return _several(a, ids)
    return note or _thing(a, "note", ids[0] if ids else None)


def _move_notes(a: dict, _n: str | None) -> str:
    ids = list(a.get("ids") or [])
    where = f"the category {_q(a['category'])}" if a.get("category") else f"the space {_q(a.get('space'))}"
    return f"Move {_notes({**a, 'note_ids': ids, 'note_id': None}, None)} to {where}"


def _tag_note(a: dict, n: str | None) -> str:
    add = ", ".join(_q(t) for t in a.get("add") or [])
    remove = ", ".join(_q(t) for t in a.get("remove") or [])
    said = " and ".join(part for part in (add and f"add {add}", remove and f"remove {remove}") if part)
    return f"Tag {_notes(a, n)}: {said or 'no change'}"


def _edit_chats(a: dict, _n: str | None) -> str:
    act = a.get("action", "?")
    if act in ("sort", "group"):
        return f"{act.title()} your chats by {_q(a.get(act))}"
    if act == "rename":
        return f"Rename the chat {_q(a.get('chat'))} to {_q(a.get('title'))}"
    if act == "move":
        return f"Move the chat {_q(a.get('chat'))} to the folder {_q(a.get('folder'))}"
    return f"{str(act).title()} the chat {_q(a.get('chat'))}"


def _edit_contacts(a: dict, _n: str | None) -> str:
    if a.get("action") == "log":
        return f"Log with {_q(a.get('contact'))}: {_q(a.get('text'))}"
    if a.get("action") in ("nickname", "unnickname"):
        return f"{'Also call' if a['action'] == 'nickname' else 'Stop calling'} {_q(a.get('contact'))} {_q(a.get('name'))}"
    return f"Add the contact {_q(a.get('name'))}"


def _edit_goals(a: dict, n: str | None) -> str:
    act = str(a.get("action", "?")).replace("_", " ")
    what = f" {_q(a.get('item'))} in" if a.get("item") else ""
    extra = f" ({_q(a.get('value') or a.get('term') or a.get('repeat') or a.get('when'))})" if any(a.get(k) for k in ("value", "term", "repeat", "when")) else ""
    note = f" with {n or 'note #' + str(a['note_id'])}" if a.get("note_id") is not None else ""
    return f"Goals: {act}{what} {_q(a.get('goal'))}{note}{extra}"


def _add_map_node(a: dict, n: str | None) -> str:
    said = [_q(a["text"])] if a.get("text") else []
    if a.get("note_id") is not None:
        said.append(_notes(a, n))
    return f"Add {' for '.join(said) or _q(None)} to {_thing(a, 'map', a.get('board_id'))}"


def _any_title(a: dict) -> bool:
    """Whether the notes to export can be said by name, so the sentence needs no "notes" before them."""
    ids = a["note_ids"] if isinstance(a.get("note_ids"), list) else []
    return any(("note", str(i)) in (a.get(_TITLES) or {}) for i in ids[:_NAMED])


def _export_ids(a: dict) -> str:
    ids = a["note_ids"]
    return _notes(a, None) if _any_title(a) else ", ".join(f"#{i}" for i in ids[:8])


def _board(a: dict) -> str:
    return _thing(a, "board", a["board_id"]) if a.get("board_id") is not None else "the board"


#: Each confirm tool's sentence from (arguments, the note's title or None).
_LABELS = {
    "delete_note": lambda a, n: f"Move {_notes(a, n)} to the bin",
    "edit_note": lambda a, n: f"Change {_notes(a, n)}",
    "restore_note": lambda a, n: f"Bring back {_notes(a, n)} from the bin",
    "archive_note": lambda a, n: f"{'Bring back' if a.get('archived') is False else 'Archive'} {_notes(a, n)}",
    "pin_note": lambda a, n: f"{'Unpin' if a.get('pinned') is False else 'Pin'} {'the chat #' + str(a['chat_id']) if a.get('chat_id') is not None and a.get('note_id') is None else _notes(a, n)}",
    "export_note": lambda a, n: f"Export {_notes(a, n) if a.get('note_id') is not None else _q(a.get('title'))}",
    "export_notes": lambda a, n: f"Export {'' if _any_title(a) else 'notes '}" + " ".join(p for p in (
        _export_ids(a) if isinstance(a.get("note_ids"), list) else "",
        f"tagged {_q(a['tag'])}" if a.get("tag") else "", f"in {_q(a['category'])}" if a.get("category") else "", f"about {_q(a['topic'])}" if a.get("topic") else "") if p) + " as a zip",
    "delete_reminder": lambda a, n: f"Remove {_thing(a, 'reminder', a.get('reminder_id'))}",
    "link_notes": lambda a, n: f"Link {n or _thing(a, 'note', a.get('note_id'))} to {_notes({_TITLES: a.get(_TITLES), 'note_ids': _ids(a, 'other_note_id', 'other_note_ids')}, None)}",
    "unlink_notes": lambda a, n: f"Unlink {_notes(a, n)} from {_thing(a, 'note', a.get('other_note_id'))}",
    "map_from_note": lambda a, n: f"Make a map from {_notes(a, n)}",
    "add_whiteboard_card": lambda a, n: f"Put {_notes(a, n)} on {_board(a)}",
    "tag_note": _tag_note,
    "move_notes": _move_notes,
    "create_note": lambda a, n: f"Make a new note{' in ' + _q(a['category']) if a.get('category') else ''}: {_q(a.get('content'))}",
    "create_document": lambda a, n: f"Make the document {_q(a.get('title'))}",
    "edit_document": lambda a, n: f"Change {_thing(a, 'document', a.get('document_id'))}",
    "delete_document": lambda a, n: f"Delete {_thing(a, 'document', a.get('document_id'))}",
    "create_category": lambda a, n: f"Make the category {_q(a.get('name'))}",
    "delete_category": lambda a, n: f"Delete the category {_q(a.get('name'))}",
    "rename_category": lambda a, n: f"Rename the category {_q(a.get('old'))} to {_q(a.get('new'))}",
    "merge_categories": lambda a, n: f"Merge the category {_q(a.get('from'))} into {_q(a.get('into'))}",
    "rename_tag": lambda a, n: f"Rename the tag {_q(a.get('old'))} to {_q(a.get('new'))}",
    "delete_tag": lambda a, n: f"Remove the tag {_q(a.get('name'))} from every note",
    "set_setting": lambda a, n: f"Change the setting {_q(a.get('setting'))} to {_q(a.get('value'))}",
    "save_skill": lambda a, n: f"Save the skill {_q(a.get('name'))}" + (f" using {', '.join(a['tools'][:6])}" if a.get("tools") else ""),
    "delete_skill": lambda a, n: f"Delete the saved skill {_q(a.get('name'))}",
    "set_reminder": lambda a, n: f"Set a {'repeating ' if str(a.get('recurring') or 'none').lower() != 'none' else ''}reminder {_q(a.get('text'))}" + (f" for {_q(a.get('when') or a.get('due_at'))}" if a.get("when") or a.get("due_at") else "") + (f" about {_notes(a, n)}" if a.get("note_id") is not None else "") + reminder_detail.clause(a),
    "add_event": lambda a, n: f"Add the event {_q(a.get('text'))}" + (f" at {_q(a.get('when'))}" if a.get("when") else "") + (f" with {', '.join(map(str, a['people'][:5]))}" if isinstance(a.get("people"), list) and a["people"] else ""),
    "complete_reminder": lambda a, n: f"Mark {_thing(a, 'reminder', a.get('reminder_id'))} {'not done' if a.get('done') is False else 'done'}",
    "edit_chats": _edit_chats,
    "edit_contacts": _edit_contacts,
    "edit_goals": _edit_goals,
    "edit_tasks": lambda a, n: f"Tasks: {str(a.get('action', '?')).replace('_', ' ')} {_q(a.get('task') or a.get('text'))} in {_notes(a, n)}",
    "audit_link_reasons": lambda a, n: f"Check the reasons on up to {a.get('limit', 'all')} note links",
    "restore_link_reasons": lambda a, n: f"Put back the link reasons from check #{a.get('log_id', _NONE)}",
    "check_learned": lambda a, n: "Check what the notebook has learned and drop what no longer holds",
    "add_board_shape": lambda a, n: f"Add a {_q(a.get('shape'))} shape{' saying ' + _q(a['text']) if a.get('text') else ''} to {_board(a)}",
    "add_map_node": _add_map_node,
    "add_whiteboard_link": lambda a, n: f"Link {_thing(a, 'card', a.get('from_card_id'))} to {_thing(a, 'card', a.get('to_card_id'))} on the whiteboard",
    "link_map_nodes": lambda a, n: f"Link {_thing(a, 'topic', a.get('from_id'))} to {_thing(a, 'topic', a.get('to_id'))} on {_board(a)}",
    "create_mindmap": lambda a, n: f"Make the map {_q(a.get('title'))}",
    "generate_diagram": lambda a, n: f"Draw a diagram of {len(a.get('nodes') or [])} boxes on {_board(a)}",
    "duplicate_board": lambda a, n: f"Copy {_which_board(a)}",
    "rename_board": lambda a, n: f"Rename {_which_board(a)} to {_q(a.get('title'))}",
    "place_library_item": lambda a, n: f"Place {_q(a.get('ref'))} on {_board(a)}",
    "restore_board_item": lambda a, n: f"Put back {_q(a.get('item'))} on the board",
    "move_board_item": lambda a, n: f"Move {_thing(a, str(a.get('kind') or 'item'), a.get('item_id'))} on the board",
    "edit_board_item": lambda a, n: f"Change {_thing(a, str(a.get('kind') or 'item'), a.get('item_id'))} on the board",
    "delete_board_item": lambda a, n: f"Take {_thing(a, str(a.get('kind') or 'item'), a.get('item_id'))} off the board",
    "read_url": lambda a, n: f"Open {a.get('url', 'a web page')}",
    #: Whole, never cut at `_SHOWN`: these words leave the computer, so the yes is to all of them.
    "web_search": lambda a, n: f"Search the web for “{' '.join(str(a.get('query') or '?').split())}”",
    **{name: (lambda f: lambda a, n: f(a))(fn) for name, fn in _common.BROWSER_CONFIRMS.items()},
}


def _note_title(session: Session | None, arguments: dict) -> str | None:
    """The note's title in quotes when one note is named and readable; a
    private or missing note keeps its number (audit 1029 C47)."""
    if session is None or arguments.get("note_id") is None:
        return None
    try:
        return _named(_common._require_note(session, arguments))
    #: AttributeError: a session that cannot look notes up (a stub) gets the
    #: plain label; a label never stops the call.
    except (_common.ToolError, KeyError, TypeError, ValueError, AttributeError):
        return None


def _titles(session: Session | None, a: dict) -> dict:
    """The titles of what the call names, by (kind, id). What cannot be read (missing, private, sealed) is left out and
    keeps its number, as `_note_title` has it."""
    if session is None:
        return {}
    found: dict = {}
    ids = [*_ids(a, "note_id", "note_ids")[:_NAMED], *_ids(a, "other_note_id", "other_note_ids")[:_NAMED], *list(a.get("ids") or [])[:_NAMED]]
    for i in ids:
        if title := _note_title(session, {"note_id": i}):
            found[("note", str(i))] = title
    found.update(_board_titles(session, a))
    for kind, table, said in (("document", Document, "title"), ("reminder", Reminder, "text")):
        try:
            row = session.get(table, int(a[f"{kind}_id"]))
            if row is not None and str(getattr(row, said) or "").strip():
                found[(kind, str(a[f"{kind}_id"]))] = _q(getattr(row, said))
        except (KeyError, TypeError, ValueError, AttributeError):  # not named by this call, or a stub session
            continue
    return found


def _board_titles(session: Session, a: dict) -> dict:
    """The names of the boards, cards, topics and board items a call points at. A private board or note, and a
    drawn shape (which has no words), stay as numbers."""
    found: dict = {}
    wanted = [("board", "board_id"), ("map", "board_id"), ("card", "from_card_id"), ("card", "to_card_id"), ("topic", "from_id"), ("topic", "to_id")]
    if a.get("kind") in ("card", "object"):
        wanted.append((str(a["kind"]), "item_id"))
    for kind, key in wanted:
        try:
            title = _placed_words(session, kind, int(a[key]))
            if title.strip():
                found[(kind, str(a[key]))] = _q(title)
        except (KeyError, TypeError, ValueError, AttributeError):  # not named by this call, or a stub session
            continue
    return found


def _placed_words(session: Session, kind: str, row_id: int) -> str:
    """One board, card or topic's own words; empty when it is missing or private."""
    if kind in ("board", "map"):
        board = session.get(Entry, row_id)
        return "" if board is None or board.is_private else extract_title(board.content) or ""
    if kind == "card":
        card = session.get(WhiteboardNode, row_id)
        if card is None or _private(session, card.board_id):
            return ""
        return (_note_title(session, {"note_id": card.entry_id}) or "").strip("“”")
    item = session.get(WhiteboardObject, row_id)
    if item is None or _private(session, item.board_id):
        return ""
    data = json.loads(item.data)
    return str(data.get("content") or data.get("text") or "")


def _private(session: Session, board_id: int | None) -> bool:
    board = session.get(Entry, board_id) if board_id is not None else None
    return bool(board is not None and board.is_private)


def confirm_label(name: str, arguments: dict, session: Session | None = None) -> str:
    """Human sentence for the UI's confirm button, naming what it changes.

    The arguments are read in the schema's own names first (`id` for `note_id`), the one reading the executor
    gives them (`check_arguments`), so the card and the press name the same note (L-chat-808)."""
    return _sentence(name, arguments, session).replace(_NONE, "?")


def confirm_resolves(name: str, arguments: dict, session: Session | None = None) -> bool:
    """False when the sentence has to say "note #?": the call names no id to act on, so no card is drawn for it."""
    return _NONE not in _sentence(name, arguments, session)


def _outside(name: str, arguments: dict) -> str:
    """An outside server's tool (L-chat-2033): the card names the server, the tool and what it was given."""
    parts = name.split("__", 2)
    server, tool = (parts[1], parts[2]) if len(parts) == 3 else ("?", name)
    given = "; ".join(f"{k}: {_q(v)}" for k, v in list(arguments.items())[:3] if not str(k).startswith("__"))
    return f"Run {tool} on the outside server {server}" + (f" ({given})" if given else "")


def _sentence(name: str, arguments: dict, session: Session | None) -> str:
    from tessellate.ai.tools.tool_run import check_arguments

    arguments, _problem = check_arguments(name, dict(arguments or {}))
    label = _LABELS.get(name)
    if label is None and name.startswith("mcp__"):
        return _outside(name, arguments or {})
    if label is None:
        words = name.replace("_", " ")
        return f"{words[:1].upper()}{words[1:]}"
    try:
        arguments = {**(arguments or {}), _TITLES: _titles(session, arguments or {})}
        return label(arguments, _note_title(session, arguments))
    except (TypeError, ValueError, AttributeError, KeyError):
        words = name.replace("_", " ")
        return f"{words[:1].upper()}{words[1:]}: {_q({k: v for k, v in (arguments or {}).items() if k != _TITLES})}"
