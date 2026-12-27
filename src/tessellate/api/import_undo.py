"""Undo and redo of one import, from the report it left (L-general-10201, 10206).

The report keeps every row the import made (`entry/made_rows.py`), so the step still works after a reload or a restart.
Undo bins the notes, boards, documents, recordings, links and reminders it made, takes its files and chats out, gives an
updated page's note its old words again, and removes the categories left holding nothing; redo puts each of those back.

**What a person did since stays** (`_changed`, one check for every kind: `entry/touched.py`): Undo is for the import, not
for the work done on it after, and the report says how many stay before the press. What such a thing is made of stays
with it (`_staying`): the file a note shows, its reminders, the page a sub-page is under. Bring back keeps to the same
rule: a page written in after the Undo keeps those words.

What went is written into the report as it goes, so an Undo the app was closed in the middle of is finished by the next
press, and Redo brings back both halves.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from tessellate.api import routes_bin, routes_entries_history, routes_files
from tessellate.api.routes_bin import asked
from tessellate.core import deps, media_gc, undo_bin
from tessellate.core.database import Bookmark, Category, Conversation, Document, DocumentBookmark, DocumentLink, Entry, EntryBookmark, EntryLink
from tessellate.core.database import EntryRevision, Filed, MediaUpload, Recording, Reminder, WhiteboardNode
from tessellate.entry import import_report, manager, manager_categories, manager_text, touched
from tessellate.entry.bin import including_binned
from tessellate.entry.filing_check import WORDS_FILED
from tessellate.entry.made_rows import MadeRows
from tessellate.repo import content, conversations

_AT_ONCE = 500
#: A print no row has: changed already.
_BY_HAND = ""
_CHAT = "imported chat"
#: One at a time: a second press waits, then finds it done.
_ONE = threading.Lock()


#: The kinds with a bin of their own: `{kind: (table, into the bin, its name in the undo table)}`.
_BINNED: dict[str, tuple[type, Callable, str]] = {
    f"{name}s": (model, routes_bin.INTO[name], name)
    for name, model in (("document", Document), ("recording", Recording), ("bookmark", Bookmark), ("reminder", Reminder))
}
_OTHERS = {kind: model for kind, (model, _, _) in _BINNED.items()} | {"media": MediaUpload, "chats": Conversation}
_ALL = {"notes": Entry, "updated": Entry} | _OTHERS | {"categories": Category}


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
    """What this import made, and how it left each thing, for its report: asked as soon as it is all written, so what a
    person does from then on shows."""
    ids = {kind: list(rows.ids[kind]) for kind in touched.KINDS}
    with _every_space(session):
        marks = touched.marks(session, ids)
        for note in touched.done_by_hand(session, rows):
            marks["notes"][str(note)] = _BY_HAND
        words = touched.words(session, [note for note, _ in rows.updated()])
        return ids | {"marks": marks, "updated": [[note, version, words[note]] for note, version in rows.updated()]}


def _by_id(session: Session, model: type, ids: list[int]) -> list:
    """The rows of these ids, the bin's too."""
    with including_binned(session):
        return [row for at in range(0, len(ids), _AT_ONCE) for row in session.scalars(select(model).where(model.id.in_(ids[at : at + _AT_ONCE])))]


# --- what has been changed since ------------------------------------------------------


def _changed(session: Session, report: dict) -> dict[str, set[int]]:
    """What a person has done something with since the import made it, by kind; `updated`: the pages it wrote over whose
    words or tags are not the import's any more."""
    wanted = report["made"]
    words = touched.words(session, [note for note, *_ in wanted["updated"]])
    return touched.since(session, {kind: wanted[kind] for kind in touched.KINDS}, wanted["marks"]) | {
        "updated": {note for note, _, said in wanted["updated"] if note in words and words[note] != said}}


def _staying(session: Session, report: dict, changed: dict[str, set[int]]) -> dict[str, set[int]]:
    """Those, and what each is made of: the notes on a board, a note's reminders, documents, links and recording, a
    page's links, and the page or note each is under (binning a page takes its sub-pages with it)."""
    stay = {kind: set(ids) for kind, ids in changed.items()}

    def also(kind: str, wanted: InstrumentedAttribute, of: InstrumentedAttribute, holders: str) -> None:
        ids = sorted(stay[holders])
        for at in range(0, len(ids), _AT_ONCE):
            stay[kind] |= set(session.scalars(select(wanted).where(of.in_(ids[at : at + _AT_ONCE]))))

    also("notes", WhiteboardNode.entry_id, WhiteboardNode.board_id, "notes")
    for kind, model in (("notes", Entry), ("documents", Document)):
        if kind == "documents":
            also(kind, DocumentLink.document_id, DocumentLink.entry_id, "notes")
        parents = {row.id: row.parent_id for row in _by_id(session, model, report["made"][kind])}
        for row_id in list(stay[kind]):
            while (row_id := parents.get(row_id)) and row_id not in stay[kind]:
                stay[kind].add(row_id)
    also("reminders", Reminder.id, Reminder.entry_id, "notes")
    also("reminders", Reminder.id, Reminder.document_id, "documents")
    also("recordings", Recording.id, Recording.entry_id, "notes")
    also("bookmarks", EntryBookmark.bookmark_id, EntryBookmark.entry_id, "notes")
    also("bookmarks", DocumentBookmark.bookmark_id, DocumentBookmark.document_id, "documents")
    return {kind: ids if kind == "updated" else ids & set(report["made"][kind]) for kind, ids in stay.items()}


def _counted(session: Session, changed: dict[str, set[int]]) -> list:
    """The things a person changed that are still here, each once: a reminder of a changed note counts as that note."""
    rows = dict.fromkeys(row for kind, model in _ALL.items() for row in _live(session, model, sorted(changed.get(kind, ()))))
    return [row for row in rows if not isinstance(row, Reminder) or not (row.entry_id in changed["notes"] or row.document_id in changed["documents"])]


def _live(session: Session, model: type, ids: list[int]) -> list:
    return [row for row in _by_id(session, model, ids) if not (row.is_deleted if model is Entry else getattr(row, "deleted_at", None))]


#: What stays is named, up to this many; past them it is counted.
NAMED = 5


def _names(rows: list) -> list[str]:
    """What each is called, a private one left out: its words are not said outside its own list."""
    open_ones = [row for row in rows if not getattr(row, "is_private", False)][:NAMED]
    words = ("title", "original_name", "name", "text", "url")
    return [manager_text.display_title(row.content) if isinstance(row, Entry)
            else next((said for word in words if (said := getattr(row, word, ""))), "Untitled") for row in open_ones]


def stands(session: Session, report: dict) -> dict | None:
    """For the report's Undo, asked before the press: whether it is `undone`, how many notes would go (or come back), how
    many things stay because they were changed since (`names`), and how many more stay `beside` them. None when there is
    nothing to take back."""
    if "marks" not in report.get("made", {}):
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
        away = len(_by_id(session, Entry, done["notes"])) - len(_live(session, Entry, done["notes"]))
        return {"undone": True, "notes": away} | _say_kept(_live(session, Entry, sorted(_written_since(session, done))))
    wanted, changed = report["made"], _changed(session, report)
    stay = _staying(session, report, changed)
    here = {kind: {row.id for row in _live(session, _ALL[kind], wanted[kind])} for kind in ("notes", *_OTHERS)}
    kept = _counted(session, changed)
    if not kept and not any(here.values()) and not wanted["updated"]:
        return None
    beside = sum(len(ids & stay[kind] - changed[kind]) for kind, ids in here.items())
    return {"undone": False, "notes": len(here["notes"] - stay["notes"])} | _say_kept(kept) | ({"beside": beside} if beside > 0 else {})


def _say_kept(rows: list) -> dict:
    return {"kept": len(rows)} | ({"names": _names(rows)} if rows else {})


def _written_since(session: Session, done: dict) -> set[int]:
    """The pages given their old words again that the person has written in after."""
    words = touched.words(session, [note for note, *_ in done["updated"]])
    return {note for note, _, said in done["updated"] if words.get(note, said) != said}


# --- undo -----------------------------------------------------------------------------


def _report(report_id: str) -> dict:
    report = import_report.load(deps.get_config().data_dir, report_id)
    if report is None or "marks" not in report.get("made", {}):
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
            done = report["undone"] = {kind: [] for kind in kinds} | {"doing": True, "began": False}
        _undo(session, report, done)
        del done["doing"], done["began"]
        _keep(report)
        return done


def _undo(session: Session, report: dict, done: dict) -> None:
    wanted, changed = report["made"], _changed(session, report)
    #: Those a press the app was closed in the middle of had given their old words already: the Undo's work, not a person's.
    back = _already_back(session, wanted["updated"]) if done["began"] else set()
    changed["updated"] -= back
    changed["notes"] -= back
    done["began"] = True
    stay = _staying(session, report, changed)
    going = [entry.id for entry in _live(session, Entry, wanted["notes"]) if entry.id not in stay["notes"]]
    done["notes"] += going
    done["kept"] = len(_counted(session, changed))
    done["beside"] = 0
    _keep(report)
    given = {note for note, *_ in done["updated"]}
    old_words = [pair for pair in wanted["updated"] if pair[0] not in changed["updated"] | changed["notes"] | given]
    done["updated"] += _put_back(session, old_words, back)  # before the bin: one brought back from there and updated goes to it as it was
    _keep(report)
    manager.move_many(session, going, back=False)
    for kind, (model, take, _) in _BINNED.items():
        for row in _live(session, model, wanted[kind]):
            if row.id in stay[kind]:
                done["beside"] += row.id not in changed[kind]
            elif asked(take, row.id, session=session) is not None:
                done[kind].append(row.id)
    for row in _by_id(session, Conversation, wanted["chats"]):
        if row.id in stay["chats"]:
            continue
        done["chats"].append(undo_bin.stash(deps.get_config().data_dir, _CHAT, undo_bin.row_dict(row)))
        manager.log_action(session, "deleted", "conversation", row.id)
        conversations.delete(session, row)
    session.commit()
    _keep(report)
    _take_media(session, report, done, stay["media"])
    done["categories"] += _drop_categories(session, wanted, done["notes"], changed["categories"])


def _already_back(session: Session, updated: list) -> set[int]:
    """The pages that hold again the words the import wrote over."""
    now, out = touched.words(session, [note for note, *_ in updated]), set()
    for note, version, said in updated:
        old = session.get(EntryRevision, version)
        if old is not None and now.get(note) != said and now.get(note) == touched.words_print(old.content, old.tags):
            out.add(note)
    return out


def _take_media(session: Session, report: dict, done: dict, stay: set[int]) -> None:
    """The files out of the Library, but not one that something still here shows."""
    rows = _by_id(session, MediaUpload, report["made"]["media"])
    if not rows:
        return
    went = {("note", note) for note in done["notes"]} | {("board", note) for note in done["notes"]} | {("document", page) for page in done["documents"]}
    used, _ = media_gc.usage_map(session)
    for row in rows:
        if row.id in stay:
            continue
        if any((place["kind"], place["id"]) not in went for place in used.get(row.filename, ())):
            done["beside"] += 1
            continue
        under = row.category_id
        gone = asked(routes_files.delete_media, row.id, strip_references=False, session=session)
        if gone:
            done["media"].append([gone["undo_token"], under])
            _keep(report)


def _put_back(session: Session, updated: list, back: Iterable[int] = ()) -> list:
    """Each note an edited page wrote over, given its old words again (those in `back` have them); answers `[note, the
    version holding the new ones, a print of its words now]`."""
    out = []
    for entry_id, revision_id, *_ in updated:
        if entry_id not in back and asked(routes_entries_history.restore_revision, entry_id, revision_id, session=session) is None:
            continue
        newest = session.scalar(select(func.max(EntryRevision.id)).where(EntryRevision.entry_id == entry_id))
        out.append([entry_id, newest, touched.words(session, [entry_id])[entry_id]])
    return out


def _drop_categories(session: Session, wanted: dict, binned: list[int], changed: set[int]) -> list[dict]:
    """Each one the import made, or the filing of its notes after it, that now holds nothing live and that a person has
    not named, described or coloured; with the binned notes that were in it, for redo."""
    filed = {entry.category_id for entry in _by_id(session, Entry, binned) if entry.filing_state in (manager.AUTO_FILED, manager.STAND_IN, WORDS_FILED)}
    out = []
    for category_id in sorted({*wanted["categories"], *(filed & touched.made_by_filing(session, binned))}):
        category = session.get(Category, category_id)
        if category is None or category.name == manager.UNCATEGORISED or category_id in changed or _holds(session, category_id):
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
            return {"notes": 0, "media": 0, "updated": 0, "kept": 0}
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
    pointed = _pointed_at(session, done["notes"])
    notes = manager.move_many(session, done["notes"], back=True)
    others = {kind: [row_id for row_id in done[kind] if asked(content.restore, session, name, row_id) is not None] for kind, (_, _, name) in _BINNED.items()}
    others["chats"] = [row_id for token in done["chats"] if (row_id := _chat_back(session, data_dir, token)) is not None]
    written = _written_since(session, done)
    updated = _put_back(session, [pair for pair in done["updated"] if pair[0] not in written])
    for note, version, said in updated:
        next(old for old in wanted["updated"] if old[0] == note)[1:] = [version, said]
    wanted["media"] = [row.id for row in _by_id(session, MediaUpload, [*wanted["media"], *media])]
    session.commit()
    _mark_again(session, wanted, {"notes": notes, "media": media, "categories": list(again.values())} | others)
    for note in _pointed_at(session, notes) - pointed:  # a [[link]] typed to it while it was away
        wanted["marks"]["notes"][str(note)] = _BY_HAND
    return {"notes": len(notes), "media": len(media), "updated": len(updated), "kept": len(written)} | {kind: len(ids) for kind, ids in others.items()}


def _mark_again(session: Session, wanted: dict, back: dict[str, list[int]]) -> None:
    """How this left what it brought back, some of it under a new id. What stayed keeps the mark that says why."""
    for kind, said in touched.marks(session, back).items():
        wanted["marks"][kind] |= said


def _pointed_at(session: Session, notes: list[int]) -> set[int]:
    """Of these, the ones a note outside them links to."""
    mine = set(notes)
    return {target for at in range(0, len(notes), _AT_ONCE)
            for source, target in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id)
                                                  .where(EntryLink.target_entry_id.in_(notes[at : at + _AT_ONCE])))
            if source not in mine}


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


def _chat_back(session: Session, data_dir: Path, token: str) -> int | None:
    try:
        row, _ = undo_bin.take(data_dir, _CHAT, token)
    except HTTPException:
        return None
    if conversations.exists(session, row["id"]):
        return None
    session.add(undo_bin.row_from(Conversation, row))
    manager.log_action(session, "restored", "conversation", row["id"])
    session.commit()
    undo_bin.finish(data_dir, token)
    return row["id"]
