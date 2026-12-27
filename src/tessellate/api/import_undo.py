"""Undo and redo of one import, from the report it left (L-general-10201, 10206).

The report keeps what the import made, so the step still works after a reload or a restart. Undo bins exactly the notes and
boards it made (and the reminders its dates set), takes the files it filed out of the Library and removes the categories it
made that hold nothing else; redo puts each of those back.
"""

from __future__ import annotations

import hashlib

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.api import routes_entries_history, routes_files, routes_reminders
from tessellate.core import deps
from tessellate.core.database import Category, Entry, EntryRevision, MediaUpload
from tessellate.entry import import_report, manager, manager_categories
from tessellate.entry.bin import including_binned

_AT_ONCE = 500


def made(written: dict, categories_before: set[int], session: Session) -> dict:
    """What this import made, for its report: asked once it is all written."""
    return {"notes": written.get("ids") or [], "media": written.get("media") or [], "reminders": written.get("reminders") or [], "updated": _marked(session, written.get("rewritten") or []),
            "categories": sorted(category_ids(session) - categories_before)}


def category_ids(session: Session) -> set[int]:
    return set(session.scalars(select(Category.id)))


def _entries(session: Session, ids: list[int]) -> list[Entry]:
    with including_binned(session):
        return [e for at in range(0, len(ids), _AT_ONCE) for e in session.scalars(select(Entry).where(Entry.id.in_(ids[at : at + _AT_ONCE])))]


def _report(report_id: str) -> dict:
    report = import_report.load(deps.get_config().data_dir, report_id)
    if report is None or "made" not in report:
        raise HTTPException(status_code=404, detail="That import can no longer be undone.")
    return report


def standing(session: Session, report: dict) -> dict:
    """The report as things stand: an Undo whose notes were all restored from the Bin is no longer one."""
    done = report.get("undone")
    if not done or not done["notes"] or done["media"] or done["reminders"]:
        return report
    if not all(entry.is_deleted is False for entry in _entries(session, done["notes"])):
        return report
    del report["undone"]
    import_report.keep(deps.get_config().data_dir, report)
    return report


def undo(session: Session, report_id: str) -> dict:
    report = standing(session, _report(report_id))
    if report.get("undone"):
        return report["undone"] | {"already": True}
    wanted = report["made"]
    binned = [entry for entry in _entries(session, wanted["notes"]) if not entry.is_deleted]
    for entry in binned:
        manager.soft_delete_entry(session, entry)
    tokens, rung = [], []
    for media_id in wanted["media"]:
        row = session.get(MediaUpload, media_id)
        under = row.category_id if row else None
        try:
            tokens.append([routes_files.delete_media(media_id, strip_references=False, session=session)["undo_token"], under])
        except HTTPException:  # already gone: the rest still go
            continue
    for reminder_id in wanted["reminders"]:
        try:
            routes_reminders.delete_reminder(reminder_id, session=session)
            rung.append(reminder_id)
        except HTTPException:
            continue
    updated, kept = _put_back(session, wanted.get("updated") or [])
    done = {"notes": [e.id for e in binned], "media": tokens, "reminders": rung, "updated": updated, "kept": kept, "categories": _drop_categories(session, wanted["categories"])}
    report["undone"] = done
    import_report.keep(deps.get_config().data_dir, report)
    return done


def _marked(session: Session, rewritten: list) -> list:
    """Each note written over, the version that holds its words before, and a mark of its words now, so a later edit shows."""
    return [[entry_id, revision_id, _mark(session.get(Entry, entry_id))] for entry_id, revision_id in rewritten]


def _mark(entry: Entry | None) -> str:
    return hashlib.sha256(f"{entry.tags}\0{entry.content}".encode()).hexdigest() if entry is not None else ""


def _put_back(session: Session, rewritten: list) -> tuple[list, list[int]]:
    """Each note an edited page wrote over, given its old words again: the versions that hold the new ones, and the notes
    left alone because they were edited since. By their words: edits in one sitting do not each save a version."""
    out, kept = [], []
    for entry_id, revision_id, mark in rewritten:
        if _mark(session.get(Entry, entry_id)) != mark:
            kept.append(entry_id)
            continue
        try:
            routes_entries_history.restore_revision(entry_id, revision_id, session=session)
        except HTTPException:
            continue
        out.append([entry_id, session.scalar(select(func.max(EntryRevision.id)).where(EntryRevision.entry_id == entry_id))])
    return _marked(session, out), kept


def _drop_categories(session: Session, ids: list[int]) -> list[dict]:
    """Each one the import made that now holds no live note, with the binned notes that were in it, for redo."""
    out = []
    for category_id in ids:
        category = session.get(Category, category_id)
        if category is None or category.name == manager.UNCATEGORISED:
            continue
        if session.scalar(select(func.count()).select_from(Entry).where(Entry.category_id == category_id, Entry.is_deleted.is_(False))):
            continue
        with including_binned(session):
            held = list(session.scalars(select(Entry.id).where(Entry.category_id == category_id)))
        out.append({"was": category_id, "name": category.name, "space": category.workspace_id, "place": category.colour_place, "notes": held})
        manager_categories.delete_category(session, category_id, remember_binned=True)
    return out


def redo(session: Session, report_id: str) -> dict:
    report = _report(report_id)
    done = report.get("undone")
    if not done:
        return {"notes": 0, "media": 0}
    again: dict[int, int] = {}
    for kept in done["categories"]:
        category = manager.get_or_create_category(session, kept["name"], workspace_id=kept["space"])
        manager.take_place(session, category, kept.get("place"))
        again[kept["was"]] = category.id
        for entry in _entries(session, kept["notes"]):
            entry.category_id, entry.binned_category, entry.binned_place = category.id, None, None
    session.commit()
    media = []
    for token, under in done["media"]:
        try:
            media.append(routes_files.restore_media(routes_files.RestoreBody(token=token), session=session).id)
        except HTTPException:
            continue
        if under in again:
            session.get(MediaUpload, media[-1]).category_id = again[under]
    notes = [entry for entry in _entries(session, done["notes"]) if entry.is_deleted]
    for entry in notes:
        manager.restore_entry(session, entry)
    session.commit()
    for reminder_id in done["reminders"]:
        try:
            routes_reminders.restore_reminder(reminder_id, session=session)
        except HTTPException:
            continue
    updated, _ = _put_back(session, done.get("updated") or [])
    report["made"] |= {"updated": updated, "media": media, "categories": sorted(again.values()) or report["made"]["categories"]}
    del report["undone"]
    import_report.keep(deps.get_config().data_dir, report)
    return {"notes": len(notes), "media": len(media), "updated": len(report["made"]["updated"])}
