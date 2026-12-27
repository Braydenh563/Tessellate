"""The `move_notes` tool: file notes under a category, or send them to a space.

Bulk re-filing was the one organising job the agent could not do (BACKLOG 14,
OPEN row 1374). It uses `entry/moving.py`, the same code the Move buttons and
the Spaces menu use, so a note moved by Atlas is moved exactly as one moved by
hand. It is marked destructive: the app shows what will move and asks before it
runs. It is undoable: the result carries the call that puts every note back
(its old category and whether a person had filed it, or its old space).
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, Space
from tessellate.core.listing import numbered
from tessellate.entry import manager, moving, saved_words
from tessellate.repo import library_meta

from ._common import ToolError, drop_if_empty, missing_category, put_stamp, stamp, stamped

#: Notes one call may move. A whole category is a `merge_categories`; this is
#: for a chosen handful, and a bigger list is a sign the ids were guessed.
MAX_MOVE = 100


def _note_ids(args: dict) -> list[int]:
    ids: list[int] = []
    for value in args.get("ids") or []:
        try:
            ids.append(int(value))
        except (TypeError, ValueError) as exc:
            raise ToolError(f"“{value}” is not a note id.") from exc
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise ToolError("No note ids were given.")
    if len(ids) > MAX_MOVE:
        raise ToolError(f"Move at most {MAX_MOVE} notes at a time; {len(ids)} were given.")
    return ids


def _live_notes(session: Session, ids: list[int], binned: bool = False) -> list[Entry]:
    """The notes by id; `binned` also takes those in the bin (an Undo files them back, they stay binned)."""
    query = select(Entry).where(Entry.id.in_(ids))
    entries = list(session.scalars(query if binned else query.where(Entry.is_deleted.is_(False))))
    found = {e.id for e in entries}
    missing = [i for i in ids if i not in found]
    if missing:
        shown = ", ".join(f"#{i}" for i in missing[:8])
        raise ToolError(f"No note with the id {shown}. Nothing was moved.")
    return entries


def _find_space(session: Session, wanted: str) -> Space:
    import tessellate.ai.tools.names as names  # at call time: the tools package loads this module

    text = names.space(session, wanted.strip())  # "wrok" is Work
    found = session.get(Space, text) or session.scalar(select(Space).where(func.lower(Space.name) == text.lower()))
    if found is None:
        known = ", ".join(f"“{s.name}”" for s in session.scalars(select(Space)).all()[:12])
        raise ToolError(f"There is no space called “{wanted}”." + (f" The ones that exist are {known}." if known else ""))
    return found


def _categories_back(session: Session, rows: list) -> int:
    """Each note back in the category it came from; how many moved."""
    groups: dict[tuple[str, bool], list[int]] = {}
    for row in rows:
        groups.setdefault((str(row.get("category") or manager.UNCATEGORISED), bool(row.get("user_filed"))), []).append(int(row["id"]))
    found = {int(row["id"]): entry.edited_at for row in rows if (entry := session.get(Entry, int(row["id"])))}
    count = sum(len(moving.to_category(session, _live_notes(session, note_ids), name, filed)) for (name, filed), note_ids in groups.items())
    for row in rows:
        if entry := session.get(Entry, int(row["id"])):
            put_stamp(entry, row.get("stamp"), found[entry.id])
    session.commit()
    return count


def _spaces_back(session: Session, spaces: dict) -> int:
    """Each note back in the space it came from; how many moved."""
    by_space: dict[str, list[int]] = {}
    for note_id, space_id in spaces.items():
        by_space.setdefault(str(space_id), []).append(int(note_id))
    return sum(moving.to_space(session, space_id, note_ids)["moved"] for space_id, note_ids in by_space.items())


def _put_back(session: Session, args: dict) -> dict | None:
    """An undo's own call: the arguments the move returned, applied in reverse."""
    if isinstance(library := args.get("restore_library"), dict):
        kinds = {kind: [int(i) for i in library.get(kind) or []] for kind in library_meta.MODELS}
        count = library_meta.file_back(session, str(args.get("category") or ""), kinds)
        session.commit()
        return {"restored": count, "label": f"ph:arrow-u-up-left Filed {count} from the Library back"}
    if isinstance(queries := args.get("restore_queries"), dict):
        back = sum(len(rows) for rows in saved_words.put_back(session, queries).values())
        return {"restored": back, "label": f"ph:arrow-u-up-left Put {back} saved search{'' if back == 1 else 'es'} or document{'' if back == 1 else 's'} back"}
    categories, spaces = args.get("restore_categories"), args.get("restore_spaces")
    if not categories and not spaces:
        return None
    count = _categories_back(session, categories) if isinstance(categories, list) else 0
    count += _spaces_back(session, spaces) if isinstance(spaces, dict) else 0
    if args.get("drop_category"):
        drop_if_empty(session, str(args["drop_category"]))
    return {"restored": count, "label": f"ph:arrow-u-up-left Put {numbered(count, 'note')} back"}


def _describe(session: Session, name: str, description: str) -> None:
    """A category an Undo made again gets its old description back (one that has its own is left alone)."""
    if description.strip():
        row = manager.get_or_create_category(session, name)
        if not row.description:
            row.description = description.strip()[:500]
            session.commit()


def _titled(previous: list[dict], entries: list) -> list[dict]:
    """The undo's rows with each note's title, so the change shows which note went where (L-general-758)."""
    from tessellate.ai.study import note_title  # the reader itself: composer_frame is the composer's door (boundary cap)

    titles = {e.id: note_title(e.content, size=50) for e in entries}
    return [{**row, "title": titles.get(row["id"], "")} for row in previous]


def _stamps(previous: list[dict], entries: list, stamps: dict) -> list[dict]:
    """The undo's rows with what each note's stamp was before the move."""
    now = {e.id: e for e in entries}
    return [{**row, "stamp": stamped(stamps[row["id"]], now[row["id"]])} for row in previous]


def _made(session: Session, category: str) -> dict:
    """What an Undo takes away with the move: the category, when the move makes it."""
    return {"drop_category": category} if missing_category(session, category) else {}


def _to_category(session: Session, args: dict, entries: list, category: str) -> dict:
    made = _made(session, category)
    stamps = {e.id: stamp(e) for e in entries}
    try:
        previous = moving.to_category(session, entries, category)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    _describe(session, category, str(args.get("description") or ""))
    if not previous:
        return {"moved": 0, "category": category, "label": f"ph:folder Already in “{category}”"}
    return {
        "moved": len(previous),
        "category": category,
        "ids": [row["id"] for row in previous],
        "label": f"ph:folder Moved {numbered(len(previous), 'note')} to “{category}”",
        "undo": {"tool": "move_notes", "arguments": {"ids": [row["id"] for row in previous], "restore_categories": _titled(_stamps(previous, entries, stamps), entries),
                                                     **made}},
    }


def _move_notes(session: Session, args: dict) -> dict:
    """Move notes into a category (by name, made when new) or into a space."""
    restored = _put_back(session, args)
    if restored is not None:
        return restored
    ids = _note_ids(args)
    category = str(args.get("category") or "").strip()
    space = str(args.get("space") or "").strip()
    if bool(category) == bool(space):
        raise ToolError("Say where they go: either a category or a space, not both.")
    entries = _live_notes(session, ids, bool(args.get("include_binned")))
    if category:
        return _to_category(session, args, entries, category)
    target = _find_space(session, space)
    try:
        result = moving.to_space(session, target.id, ids)
    except (ValueError, LookupError) as exc:
        raise ToolError(str(exc)) from exc
    if not result["moved"]:
        return {"moved": 0, "space": target.name, "label": f"ph:squares-four Already in “{target.name}”"}
    return {
        "moved": result["moved"],
        "space": target.name,
        "ids": [int(i) for i in result["from"]],
        "label": f"ph:squares-four Moved {numbered(result['moved'], 'note')} to the space “{target.name}”",
        "undo": {"tool": "move_notes", "arguments": {"ids": [int(i) for i in result["from"]], "restore_spaces": result["from"]}},
    }
