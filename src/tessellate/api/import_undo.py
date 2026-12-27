"""Undo and redo of one import, from the report it left (L-general-10201, 10206).

The report keeps every row the import made (`entry/made_rows.py`), so the step still works after a reload or a restart.
Undo bins the notes, boards, documents, recordings, links and reminders it made, takes its files and chats out, gives an
updated page's note its old words again, and removes the categories left holding nothing; redo puts each of those back.

**What has been written in since stays** (`_kept`): Undo is for the import, not for the work done on it after, and the
report says how many stay before the press. A file such a note shows stays with it, and so do its reminders.

What went is written into the report as it goes, so an Undo the app was closed in the middle of is finished by the next
press, and Redo brings back both halves.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.api import routes_bin, routes_entries_history, routes_files
from tessellate.api.routes_bin import asked
from tessellate.core import clock, deps, media_gc, undo_bin
from tessellate.core.database import Bookmark, Category, Conversation, Document, Entry, EntryRevision, Filed, MediaUpload, Recording, Reminder
from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry import import_report, manager, manager_categories, manager_text
from tessellate.entry.bin import including_binned
from tessellate.entry.filing_check import WORDS_FILED
from tessellate.entry.made_rows import MadeRows
from tessellate.repo import content, conversations

_AT_ONCE = 500
_CHAT = "imported chat"
#: One at a time: a second press waits, then finds it done.
_ONE = threading.Lock()


#: The kinds with a bin of their own: `{kind: (table, into the bin, its name in the undo table)}`.
_BINNED: dict[str, tuple[type, Callable, str]] = {
    f"{name}s": (model, routes_bin.INTO[name], name)
    for name, model in (("document", Document), ("recording", Recording), ("bookmark", Bookmark), ("reminder", Reminder))
}
_OTHERS = {kind: model for kind, (model, _, _) in _BINNED.items()} | {"media": MediaUpload, "chats": Conversation}


@contextmanager
def _every_space(session: Session) -> Iterator[None]:
    """An import can fill several spaces, and its report opens from any: read past the one the page is in. A locked
    private space stays shut."""
    space = session.info.pop("workspace_id", None)
    try:
        yield
    finally:
        if space is not None:
            session.info["workspace_id"] = space


def made(rows: MadeRows, session: Session) -> dict:
    """What this import made, for its report: asked once it is all written."""
    ids = {kind: list(found) for kind, found in rows.ids.items() if kind != "revisions"}
    with _every_space(session):
        return ids | _as_left(session, rows)


def _as_left(session: Session, rows: MadeRows) -> dict:
    """How the import left what it wrote, so a change since shows. `filed_after`: a category past this one was made by
    the filing of its notes, which comes after."""
    boards = [entry.id for entry in _by_id(session, Entry, rows.ids["notes"]) if entry.is_board]
    updated = [[*pair, _digest(session.get(Entry, pair[0]).content)] for pair in rows.updated()]
    return {"updated": updated, "boards": [[board, _board_digest(session, board)] for board in boards],
            "filed_after": session.connection().scalar(select(func.max(Category.__table__.c.id))) or 0}


def _by_id(session: Session, model: type, ids: list[int]) -> list:
    """The rows of these ids, the bin's too."""
    with including_binned(session):
        return [row for at in range(0, len(ids), _AT_ONCE) for row in session.scalars(select(model).where(model.id.in_(ids[at : at + _AT_ONCE])))]


# --- what has been changed since ------------------------------------------------------


def _digest(*parts: object) -> str:
    return hashlib.sha1("\x1f".join(str(part) for part in parts).encode(), usedforsecurity=False).hexdigest()


def _board_digest(session: Session, board_id: int) -> str:
    """What is on a board and where: a shape added, moved or written in changes it."""
    parts: list = []
    for model in (WhiteboardNode, WhiteboardObject, WhiteboardSketch):
        table = model.__table__
        parts += [tuple(row) for row in session.execute(select(table).where(table.c.board_id == board_id).order_by(table.c.id))]
    return _digest(*parts)



def _kept(session: Session, report: dict) -> dict[str, set[int]]:
    """The notes (boards among them), documents and chats changed since the import made them, by kind.
    A note's own history has a version for each time its words were changed, and an import writes none for a new note."""
    wanted, kept = report["made"], {}
    notes = wanted["notes"]
    kept["notes"] = {found for at in range(0, len(notes), _AT_ONCE)
                     for found in session.scalars(select(EntryRevision.entry_id).where(EntryRevision.entry_id.in_(notes[at : at + _AT_ONCE])))}
    kept["notes"] |= {board for board, digest in wanted["boards"] if _board_digest(session, board) != digest}
    kept["updated"] = {entry_id for entry_id, _, digest in wanted["updated"]
                       if (entry := session.get(Entry, entry_id)) is None or _digest(entry.content) != digest}
    since = datetime.fromisoformat(report["finished_at"]).astimezone(timezone.utc)
    kept["documents"] = {row.id for row in _by_id(session, Document, wanted["documents"]) if clock.aware_utc(row.updated_at) > since}
    mine = set(wanted["documents"])
    #: Binning a document takes its pages with it, and one added since is not the import's.
    under = session.execute(select(Document.id, Document.parent_id).where(Document.parent_id.in_(mine))) if mine else ()
    kept["documents"] |= {parent for page, parent in under if page not in mine}
    kept["chats"] = {row.id for row in _by_id(session, Conversation, wanted["chats"]) if clock.aware_utc(row.updated_at) > since}
    return kept


def _live(session: Session, model: type, ids: list[int]) -> list:
    return [row for row in _by_id(session, model, ids) if not (row.is_deleted if model is Entry else getattr(row, "deleted_at", None))]


#: What stays is named, up to this many; past them it is counted.
NAMED = 5


def _names(rows: list) -> list[str]:
    """What each is called, a private one left out: its words are not said outside its own list."""
    open_ones = [row for row in rows if not getattr(row, "is_private", False)][:NAMED]
    return [manager_text.display_title(row.content) if isinstance(row, Entry) else row.title or "Untitled" for row in open_ones]


def stands(session: Session, report: dict) -> dict | None:
    """For the report's Undo, asked before the press: whether it is `undone`, how many notes and other things would go
    (or come back), and how many stay because they were changed since. None when there is nothing to take back."""
    if "made" not in report:
        return None
    with _every_space(session):
        return _stands(session, report)


def is_undone(session: Session, report: dict | None) -> bool:
    """Whether its Undo stands: seen through, and something it took is still away. One whose every item was restored
    from the Bin by hand has nothing left to bring back, and the import can be undone again."""
    done = (report or {}).get("undone")
    if not done or done.get("doing"):
        return False
    folder = deps.get_config().data_dir
    held = any(undo_bin.holds(folder, token) for token in [*done["chats"], *(token for token, _ in done["media"])])
    return bool(done["updated"]) or held or any(
        len(_live(session, model, done[kind])) < len(_by_id(session, model, done[kind]))
        for kind, model in [("notes", Entry), *((kind, model) for kind, (model, _, _) in _BINNED.items())])


def _stands(session: Session, report: dict) -> dict | None:
    done = report.get("undone")
    if is_undone(session, report):
        return {"undone": True, "notes": len(done["notes"]), "kept": 0}
    kept, wanted = _kept(session, report), report["made"]
    notes = [entry.id for entry in _live(session, Entry, wanted["notes"])]
    other = sum(len(_live(session, model, wanted[kind])) for kind, model in _OTHERS.items())
    stay = [row for kind, model in (("notes", Entry), ("updated", Entry), ("documents", Document), ("chats", Conversation))
            for row in _live(session, model, sorted(kept[kind]))]
    left = len(stay)
    going = len(notes) + other + len(wanted["updated"]) - left
    if not going and not left:
        return None
    return {"undone": False, "notes": len(set(notes) - kept["notes"]), "kept": left} | ({"names": _names(stay)} if left else {})


# --- undo -----------------------------------------------------------------------------


def _report(report_id: str) -> dict:
    report = import_report.load(deps.get_config().data_dir, report_id)
    if report is None or "made" not in report:
        raise HTTPException(status_code=404, detail="That import can no longer be undone.")
    return report


def _keep(report: dict) -> None:
    import_report.keep(deps.get_config().data_dir, report)


def undo(session: Session, report_id: str) -> dict:
    with _ONE, _every_space(session):
        report = _report(report_id)
        done = report.get("undone")
        if is_undone(session, report):
            return done | {"already": True}
        if done and not done.get("doing"):  # all of it restored by hand
            done = None
        if not done:
            kinds = (*_BINNED, "notes", "media", "chats", "updated", "categories")
            done = report["undone"] = {kind: [] for kind in kinds} | {"doing": True}
        _undo(session, report, done)
        del done["doing"]
        _keep(report)
        return done


def _undo(session: Session, report: dict, done: dict) -> None:
    wanted, kept = report["made"], _kept(session, report)
    going = [entry.id for entry in _live(session, Entry, wanted["notes"]) if entry.id not in kept["notes"]]
    done["notes"] += going
    _keep(report)
    manager.move_many(session, going, back=False)
    #: Read before anything is put back: giving a page its old words is a change of its own.
    old_words = [pair for pair in wanted["updated"] if pair[0] not in kept["updated"]]
    done["kept"] = len(_live(session, Entry, sorted(kept["notes"] | kept["updated"])))
    for kind, (model, take, _) in _BINNED.items():
        for row in _live(session, model, wanted[kind]):
            stays = row.id in kept.get(kind, ()) or (kind == "reminders" and row.entry_id in kept["notes"])
            done["kept"] += kind == "documents" and stays
            if not stays and asked(take, row.id, session=session) is not None:
                done[kind].append(row.id)
    for row in _by_id(session, Conversation, wanted["chats"]):
        if row.id in kept["chats"]:
            done["kept"] += 1
            continue
        done["chats"].append(undo_bin.stash(deps.get_config().data_dir, _CHAT, undo_bin.row_dict(row)))
        manager.log_action(session, "deleted", "conversation", row.id)
        conversations.delete(session, row)
    session.commit()
    _keep(report)
    _take_media(session, report, done)
    done["updated"] += _put_back(session, old_words)
    _keep(report)
    done["categories"] += _drop_categories(session, wanted, done["notes"])


def _take_media(session: Session, report: dict, done: dict) -> None:
    """The files out of the Library, but not one that something still here shows."""
    rows = _by_id(session, MediaUpload, report["made"]["media"])
    if not rows:
        return
    went = {("note", note) for note in done["notes"]} | {("board", note) for note in done["notes"]} | {("document", page) for page in done["documents"]}
    used, _ = media_gc.usage_map(session)
    for row in rows:
        if any((place["kind"], place["id"]) not in went for place in used.get(row.filename, ())):
            continue
        under = row.category_id
        gone = asked(routes_files.delete_media, row.id, strip_references=False, session=session)
        if gone:
            done["media"].append([gone["undo_token"], under])
            _keep(report)


def _put_back(session: Session, updated: list) -> list:
    """Each note an edited page wrote over, given its old words again; answers `[note, the version holding the new ones]`."""
    out = []
    for entry_id, revision_id, *_ in updated:
        if asked(routes_entries_history.restore_revision, entry_id, revision_id, session=session) is None:
            continue
        out.append([entry_id, session.scalar(select(func.max(EntryRevision.id)).where(EntryRevision.entry_id == entry_id))])
    return out


def _drop_categories(session: Session, wanted: dict, binned: list[int]) -> list[dict]:
    """Each one the import made, or the filing of its notes after it, that now holds nothing live; with the binned notes
    that were in it, for redo."""
    filed = {entry.category_id for entry in _by_id(session, Entry, binned) if entry.filing_state in (manager.AUTO_FILED, manager.STAND_IN, WORDS_FILED)}
    out = []
    for category_id in sorted({*wanted["categories"], *(found for found in filed if found and found > wanted["filed_after"])}):
        category = session.get(Category, category_id)
        if category is None or category.name == manager.UNCATEGORISED or _holds(session, category_id):
            continue
        with including_binned(session):
            held = list(session.scalars(select(Entry.id).where(Entry.category_id == category_id)))
        out.append({"row": undo_bin.row_dict(category), "notes": held})
        manager_categories.delete_category(session, category_id, remember_binned=True)
    return out


def _holds(session: Session, category_id: int) -> bool:
    if session.scalar(select(func.count()).select_from(Entry).where(Entry.category_id == category_id, Entry.is_deleted.is_(False))):
        return True
    return any(session.scalar(select(func.count()).select_from(model).where(model.category_id == category_id)) for model in Filed.__subclasses__())


# --- redo -----------------------------------------------------------------------------


def redo(session: Session, report_id: str) -> dict:
    with _ONE, _every_space(session):
        report = _report(report_id)
        done = report.get("undone")
        if not done:
            return {"notes": 0, "media": 0, "updated": 0}
        back = _redo(session, report, done)
        del report["undone"]
        _keep(report)
        return back


def _redo(session: Session, report: dict, done: dict) -> dict:
    data_dir, wanted = deps.get_config().data_dir, report["made"]
    again = _categories_back(session, done["categories"])
    wanted["categories"] = [again.get(old, old) for old in wanted["categories"]]
    media = []
    for token, under in done["media"]:
        found = asked(routes_files.restore_media, routes_files.RestoreBody(token=token), session=session)
        if found is None:
            continue
        media.append(found.id)
        if under in again:
            session.get(MediaUpload, found.id).category_id = again[under]
    session.commit()
    notes = manager.move_many(session, done["notes"], back=True)
    others = {kind: sum(asked(content.restore, session, name, row_id) is not None for row_id in done[kind]) for kind, (_, _, name) in _BINNED.items()}
    others["chats"] = sum(_chat_back(session, data_dir, token) for token in done["chats"])
    for pair in _put_back(session, done["updated"]):
        changed = next(old for old in wanted["updated"] if old[0] == pair[0])
        changed[1:] = [pair[1], _digest(session.get(Entry, pair[0]).content)]
    wanted["media"] = [row.id for row in _by_id(session, MediaUpload, [*wanted["media"], *media])]
    session.commit()
    return {"notes": len(notes), "media": len(media), "updated": len(done["updated"]), **others}


def _categories_back(session: Session, dropped: list[dict]) -> dict[int, int]:
    """Each with its colour, icon and words, and its notes in it again; `{old id: new id}`."""
    again: dict[int, int] = {}
    for kept in dropped:
        row = kept["row"]
        here = session.scalar(select(Category).where(Category.name == row["name"], Category.workspace_id == row["workspace_id"]))
        if here is None:
            here = undo_bin.row_from(Category, row | {"colour_place": None}, keep_id=session.get(Category, row["id"]) is None)
            session.add(here)
            session.flush()
            manager.take_place(session, here, row["colour_place"])
        again[row["id"]] = here.id
        for entry in _by_id(session, Entry, kept["notes"]):
            if entry.is_deleted and entry.binned_category:  # one restored by hand since is where the person has it
                entry.category_id, entry.binned_category, entry.binned_place = here.id, None, None
    session.commit()
    return again


def _chat_back(session: Session, data_dir: Path, token: str) -> bool:
    try:
        row, _ = undo_bin.take(data_dir, _CHAT, token)
    except HTTPException:
        return False
    if conversations.exists(session, row["id"]):
        return False
    session.add(undo_bin.row_from(Conversation, row))
    manager.log_action(session, "restored", "conversation", row["id"])
    session.commit()
    undo_bin.finish(data_dir, token)
    return True
