"""Undo and redo of one import, from the report it left (L-general-10201, 10206).

The report keeps every row the import made (`entry/made_rows.py`), so the step still works after a reload or a restart.
Undo bins the notes, boards, documents, recordings, links and reminders it made, takes its files and chats out, gives an
updated page's note its old words again, and removes the categories left holding nothing; redo puts each of those back.

**What a person did since stays** (`_changed`, one check for every kind: `entry/touched.py`): Undo is for the import, not
for the work done on it after, and the report says how many stay before the press. What such a thing is made of stays
with it (`repo/imports.staying`): the file a note shows, its reminders, the page a sub-page is under. Bring back keeps to the same
rule: a page written in after the Undo keeps those words.

Undo is one change, all of it or none (`core/one_change.py`), and what went is written into the report with it; one the
app was closed in the middle of is finished by the next press. Bring back brings back all of the import that is in the
Bin, also what a person restored and deleted again: that press asks for the whole import.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.api import routes_bin, routes_entries_history, routes_files
from tessellate.api.routes_bin import asked
from tessellate.core import deps, file_bin, file_drop, media_gc, undo_bin
from tessellate.core.database import Category, Conversation, Entry
from tessellate.core.one_change import whole
from tessellate.entry import import_report, manager, manager_categories, manager_text, touched
from tessellate.entry.filing_check import WORDS_FILED
from tessellate.entry.made_rows import MadeRows
from tessellate.repo import content, conversations, imports

#: A print no row has: changed already.
_BY_HAND = ""
_CHAT = "imported chat"
#: One at a time: a second press waits, then finds it done.
_ONE = threading.Lock()


def made(rows: MadeRows, session: Session) -> dict:
    """What this import made, and how it left each thing, for its report: asked as soon as it is all written, so what a
    person does from then on shows."""
    ids = {kind: list(rows.ids[kind]) for kind in touched.KINDS}
    with imports.every_space(session):
        marks = touched.marks(session, ids)
        for note in touched.done_by_hand(session, rows):
            marks["notes"][str(note)] = _BY_HAND
        words = touched.words(session, [note for note, _ in rows.updated()])
        return ids | {"marks": marks, "updated": [[note, version, words[note]] for note, version in rows.updated()]}


# --- what has been changed since ------------------------------------------------------


def _changed(session: Session, report: dict) -> dict[str, set[int]]:
    """What a person has done something with since the import made it, by kind; `updated`: the pages it wrote over whose
    words or tags are not the import's any more."""
    wanted = report["made"]
    words = touched.words(session, [note for note, *_ in wanted["updated"]])
    return touched.since(session, {kind: wanted[kind] for kind in touched.KINDS}, wanted["marks"]) | {
        "updated": {note for note, _, said in wanted["updated"] if note in words and words[note] != said}}


def _counted(session: Session, changed: dict[str, set[int]]) -> list:
    """The things a person changed that are still here, each once: a reminder of a changed note counts as that note."""
    rows = dict.fromkeys(row for kind in imports.KINDS for row in imports.live(session, kind, sorted(changed.get(kind, ()))))
    return [row for row in rows if not imports.own_reminder(row, changed)]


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
    with imports.every_space(session):
        return _stands(session, report)


def is_undone(session: Session, report: dict | None) -> bool:
    """Whether its Undo stands: seen through, and something it took is still away, or all of it is gone for good. One
    whose every item was restored from the Bin by hand has nothing left to bring back, and the import can be undone again."""
    done = (report or {}).get("undone")
    if not done or done.get("doing"):
        return False
    taken = [(kind, done[kind]) for kind in ("notes", *imports.BINNED) if done[kind]]
    return _away(session, done) or bool(taken) and not any(imports.live(session, kind, ids) for kind, ids in taken)


def _away(session: Session, done: dict) -> bool:
    """Whether "Bring this import back" has something to bring: not once the Bin was emptied."""
    folder = deps.get_config().data_dir
    held = any(undo_bin.holds(folder, token) for token in [*done["chats"], *(kept[0] for kept in done["media"])])
    return bool(done["updated"] or held or _binned_again(session, done["media"])) or any(
        len(imports.live(session, kind, done[kind])) < len(imports.by_id(session, kind, done[kind])) for kind in ("notes", *imports.BINNED))


def _binned_again(session: Session, media: list) -> dict[str, str]:
    """Files that came back by another way and are in the Bin once more, under a token of that time: `{old: new}`.
    `[token, category, stored name]`, the name since 2026-12-27."""
    folder = deps.get_config().data_dir
    gone = {kept[2]: kept[0] for kept in media if len(kept) > 2 and not undo_bin.holds(folder, kept[0])}
    return {gone[held.stored]: held.token for held in file_bin.binned(session, folder) if held.stored in gone} if gone else {}


def _stands(session: Session, report: dict) -> dict | None:
    done = report.get("undone")
    if is_undone(session, report):
        if not _away(session, done):
            return None
        away = len(imports.by_id(session, "notes", done["notes"])) - len(imports.live(session, "notes", done["notes"]))
        return {"undone": True, "notes": away} | _say_kept(imports.live(session, "notes", sorted(_written_since(session, done))))
    wanted, changed = report["made"], _changed(session, report)
    stay = imports.staying(session, report["made"], changed)
    here = {kind: {row.id for row in imports.live(session, kind, wanted[kind])} for kind in ("notes", *imports.OTHERS)}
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
    with _ONE, imports.every_space(session):
        report = _report(report_id)
        done = report.get("undone")
        if is_undone(session, report):
            return done | {"already": True}
        if done and not done.get("doing"):  # all of it restored by hand
            done = None
        if not done:
            kinds = (*imports.BINNED, "notes", "media", "chats", "updated", "categories")
            done = report["undone"] = {kind: [] for kind in kinds} | {"doing": True, "began": False}
        _undo(session, report, done)
        del done["doing"], done["began"]
        _keep(report)
        return done


def _undo(session: Session, report: dict, done: dict) -> None:
    """Notes past `MOVE_AT_ONCE` go in more than one change, so that a save beside it is not refused; the rest with the last."""
    while not _undo_a_lot(session, report, done):
        pass


def _undo_a_lot(session: Session, report: dict, done: dict) -> bool:
    """One change, all of it or none; whether it was the last. The report is written just before the change is saved, so
    the app closed between the two leaves a report that says too much (`_really_done`), never one that says too little."""
    wanted = report["made"]
    with whole(session):
        changed = _changed(session, report)
        if done["began"]:
            _really_done(session, wanted, done)
            #: What had its old words given already is the Undo's work, not a person's.
            back = _already_back(session, wanted["updated"])
            changed["updated"] -= back
            changed["notes"] -= back
        else:
            back = set()
        done["began"] = True
        stay = imports.staying(session, wanted, changed)
        going = [entry.id for entry in imports.live(session, "notes", wanted["notes"]) if entry.id not in stay["notes"]]
        some, last = going[: manager.MOVE_AT_ONCE], len(going) <= manager.MOVE_AT_ONCE
        given = {note for note, *_ in done["updated"]}
        old_words = [pair for pair in wanted["updated"] if pair[0] not in changed["updated"] | changed["notes"] | given]
        done["updated"] += _put_back(session, old_words, back)  # before the bin: one brought back from there and updated goes to it as it was
        done["notes"] += manager.move_many(session, some, back=False)
        done["kept"], done["beside"] = len(_counted(session, changed)), 0
        if last:
            _bin_others(session, wanted, done, stay, changed)
            _chats_out(session, wanted, done, stay["chats"])
            _take_media(session, report, done, stay["media"])
            done["categories"] += _drop_categories(session, wanted, done["notes"], changed["categories"])
            done["left"] = touched.marks(session, _binned_ids(done))
        _keep(report)
    return last


def _really_done(session: Session, wanted: dict, done: dict) -> None:
    """What an Undo that was cut off wrote down and did: a change that was never saved left all of it here."""
    for kind in ("notes", *imports.BINNED):
        here = {row.id for row in imports.live(session, kind, done[kind])}
        done[kind] = [row_id for row_id in done[kind] if row_id not in here]
    stored = {row.filename for row in imports.by_id(session, "media", wanted["media"])}
    done["media"] = [kept for kept in done["media"] if kept[2] not in stored]
    done["categories"] = [kept for kept in done["categories"] if imports.category(session, kept["row"]["id"]) is None]
    now = touched.words(session, [note for note, *_ in done["updated"]])
    written = {note: said for note, _, said in wanted["updated"]}
    done["updated"] = [kept for kept in done["updated"] if now.get(kept[0]) != written[kept[0]]]


def _binned_ids(done: dict) -> dict[str, list[int]]:
    return {kind: done[kind] for kind in ("notes", *imports.BINNED)}


def _bin_others(session: Session, wanted: dict, done: dict, stay: dict[str, set[int]], changed: dict[str, set[int]]) -> None:
    """The documents, links, reminders and recordings: a page's sub-pages go with it, and are written down as it is."""
    for kind, name in imports.BINNED.items():
        here = [row.id for row in imports.live(session, kind, wanted[kind])]
        done["beside"] += len({*here} & stay[kind] - changed[kind])
        for row_id in here:
            if row_id not in stay[kind]:
                asked(routes_bin.INTO[name], row_id, session=session)
        still = {row.id for row in imports.live(session, kind, here)}
        done[kind] += [row_id for row_id in here if row_id not in still]


def _chats_out(session: Session, wanted: dict, done: dict, stay: set[int]) -> None:
    folder = deps.get_config().data_dir
    for row in imports.by_id(session, "chats", wanted["chats"]):
        if row.id in stay:
            continue
        done["chats"].append(undo_bin.stash(folder, _CHAT, undo_bin.row_dict(row)))
        file_drop.unless_committed(session, undo_bin.folder_of(folder, done["chats"][-1]))
        manager.log_action(session, "deleted", "conversation", row.id)
        conversations.delete(session, row)


def _already_back(session: Session, updated: list) -> set[int]:
    """The pages that hold again the words the import wrote over."""
    now, out = touched.words(session, [note for note, *_ in updated]), set()
    for note, version, said in updated:
        old = imports.revision(session, version)
        if old is not None and now.get(note) != said and now.get(note) == touched.words_print(old.content, old.tags):
            out.add(note)
    return out


def _take_media(session: Session, report: dict, done: dict, stay: set[int]) -> None:
    """The files out of the Library, but not one that something still here shows."""
    rows = imports.by_id(session, "media", report["made"]["media"])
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
        under, stored = row.category_id, row.filename
        gone = asked(routes_files.delete_media, row.id, strip_references=False, session=session)
        if gone:
            done["media"].append([gone["undo_token"], under, stored])


def _put_back(session: Session, updated: list, back: Iterable[int] = ()) -> list:
    """Each note an edited page wrote over, given its old words again (those in `back` have them); answers `[note, the
    version holding the new ones, a print of its words now]`."""
    out = []
    for entry_id, revision_id, *_ in updated:
        if entry_id not in back and asked(routes_entries_history.restore_revision, entry_id, revision_id, session=session) is None:
            continue
        newest = imports.newest_revision(session, entry_id)
        out.append([entry_id, newest, touched.words(session, [entry_id])[entry_id]])
    return out


def _drop_categories(session: Session, wanted: dict, binned: list[int], changed: set[int]) -> list[dict]:
    """Each one the import made, or the filing of its notes after it, that now holds nothing live and that a person has
    not named, described or coloured; with the binned notes that were in it, for redo."""
    filed = {entry.category_id for entry in imports.by_id(session, "notes", binned) if entry.filing_state in (manager.AUTO_FILED, manager.STAND_IN, WORDS_FILED)}
    out = []
    for category_id in sorted({*wanted["categories"], *(filed & touched.made_by_filing(session, binned))}):
        category = imports.category(session, category_id)
        if category is None or category.name == manager.UNCATEGORISED or category_id in changed or imports.category_holds(session, category_id):
            continue
        out.append({"row": undo_bin.row_dict(category), "notes": imports.notes_under(session, category_id)})
        manager_categories.delete_category(session, category_id, remember_binned=True)
    return out


# --- redo -----------------------------------------------------------------------------


def redo(session: Session, report_id: str) -> dict:
    with _ONE, imports.every_space(session):
        report = _report(report_id)
        done = report.get("undone")
        if not done:
            return {"notes": 0, "media": 0, "updated": 0, "kept": 0}
        back = _redo(session, report, done)
        del report["undone"]
        _keep(report)
        return back


def _redo(session: Session, report: dict, done: dict) -> dict:
    wanted = report["made"]
    by_hand = _done_while_away(session, done)
    again = _categories_back(session, done["categories"])
    wanted["categories"] = [again.get(old, old) for old in wanted["categories"]]
    media = _media_back(session, done, again)
    pointed = imports.pointed_at(session, done["notes"])
    notes = manager.move_many(session, done["notes"], back=True)
    others = {kind: _back_from_the_bin(session, kind, done[kind]) for kind in imports.BINNED}
    others["chats"] = [row_id for token in done["chats"] if (row_id := _chat_back(session, deps.get_config().data_dir, token)) is not None]
    written = _written_since(session, done)
    updated = _put_back(session, [pair for pair in done["updated"] if pair[0] not in written])
    for note, version, said in updated:
        next(old for old in wanted["updated"] if old[0] == note)[1:] = [version, said]
    wanted["media"] = [row.id for row in imports.by_id(session, "media", [*wanted["media"], *media])]
    session.commit()
    _mark_again(session, wanted, {"notes": notes, "media": media, "categories": list(again.values())} | others)
    by_hand["notes"] |= imports.pointed_at(session, notes) - pointed  # a [[link]] typed to it while it was away
    for kind, ids in by_hand.items():
        wanted["marks"][kind] |= {str(row_id): _BY_HAND for row_id in ids}
    return {"notes": len(notes), "media": len(media), "updated": len(updated), "kept": len(written)} | {kind: len(ids) for kind, ids in others.items()}


def _done_while_away(session: Session, done: dict) -> dict[str, set[int]]:
    """What a person did something with after the Undo: restored it by hand and wrote in it, whether it is here now or
    in the Bin once more. A report from before 2026-12-27 does not say how the Undo left them."""
    ids = _binned_ids(done)
    return touched.since(session, ids, done["left"]) if "left" in done else {kind: set() for kind in ids}


def _media_back(session: Session, done: dict, again: dict[int, int]) -> list[int]:
    out, moved = [], _binned_again(session, done["media"])
    for token, under, *_ in done["media"]:
        found = asked(routes_files.restore_media, routes_files.RestoreBody(token=moved.get(token, token)), session=session)
        if found is None:
            continue
        out.append(found.id)
        if under in again:
            imports.refile_upload(session, found.id, again[under])
    session.commit()
    return out


def _back_from_the_bin(session: Session, kind: str, ids: list[int]) -> list[int]:
    """Those that were in the bin and are here now: one restored by hand before is the person's, not brought back."""
    here = {row.id for row in imports.live(session, kind, ids)}
    for row_id in ids:
        if row_id not in here:
            asked(content.restore, session, imports.BINNED[kind], row_id)
    session.flush()
    return [row.id for row in imports.live(session, kind, ids) if row.id not in here]


def _mark_again(session: Session, wanted: dict, back: dict[str, list[int]]) -> None:
    """How this left what it brought back, some of it under a new id. What stayed keeps the mark that says why."""
    for kind, said in touched.marks(session, back).items():
        wanted["marks"][kind] |= said


def _categories_back(session: Session, dropped: list[dict]) -> dict[int, int]:
    """Each with its colour, icon and words, and its notes in it again; `{old id: new id}`."""
    again: dict[int, int] = {}
    for kept in dropped:
        row = kept["row"]
        here = imports.category_called(session, row["name"], row["workspace_id"])
        if here is None:
            here = undo_bin.row_from(Category, row | {"colour_place": None}, keep_id=imports.category(session, row["id"]) is None)
            imports.put_row(session, here)
            manager.take_place(session, here, row["colour_place"])
        again[row["id"]] = here.id
        for entry in imports.by_id(session, "notes", kept["notes"]):
            if entry.is_deleted and entry.binned_category:  # one restored by hand since is where the person has it
                entry.category_id, entry.binned_category, entry.binned_place = here.id, None, None
    session.commit()
    return again


def _chat_back(session: Session, data_dir: Path, token: str) -> int | None:
    try:
        row, _ = undo_bin.take(data_dir, _CHAT, token)
    except HTTPException:
        return None
    chat = undo_bin.row_from(Conversation, row)
    if conversations.exists(session, row["id"]) or conversations.twin(session, chat):
        return None
    imports.put_row(session, chat)
    manager.log_action(session, "restored", "conversation", row["id"])
    session.commit()
    undo_bin.finish(data_dir, token)
    return row["id"]
