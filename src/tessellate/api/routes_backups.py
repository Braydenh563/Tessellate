"""Storage location and backup CRUD (backup/restore/delete).

Split out of `routes_settings.py`'s "backups" section
(ROADMAP.md §0/§4).
"""

from __future__ import annotations

import contextlib
import logging
import os
import shutil
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_auth, routes_debug
from tessellate.core import backup, backup_bundle, backup_records, backup_tidy, deps, diskspace, extras, jobruns, jobs, selfcheck, stream_steps, sync_state
from tessellate.core.deps import get_session
from tessellate.entry import backup_notes, capture, manager, private_space
from tessellate.api.schemas import EntryCreate
from tessellate.api.this_computer import is_another_device, this_computer_only, without_folders

router = APIRouter(tags=["settings"])

#: Bounds on the retention setting itself, 1 (barely a safety net) to 100
#: (a number chosen to still mean something rather than "unlimited" wearing
#: a costume, on a machine writing a database backup that could itself be
#: sizeable).
MIN_RETENTION = 1
MAX_RETENTION = 100


#: One device's backup at a time, so several at once cannot all find the same place free.
_DEVICE_TURN = threading.Lock()


def _retention(config) -> int:
    return int(config.get_preference("backup_retention_count", backup.KEEP_BACKUPS))


class ReplaceBody(BaseModel):
    names: list[str] = Field(max_length=1000)


class RetentionBody(BaseModel):
    keep: int = Field(ge=MIN_RETENTION, le=MAX_RETENTION)
    #: Backups past the number are deleted only when this says so (L-general-644).
    confirm: bool = False


@router.get("/storage")
def storage_location(request: Request) -> dict:
    """Where everything actually lives on disk.

    "Where are my documents stored?" was asked outright, and the app had no
    answer anywhere in its interface. For a local-first app that is close to
    the whole promise: a notebook you can't locate is not obviously yours,
    and someone who can't see the file has no reason to believe a document
    they wrote is still there.
    """
    config = deps.get_config()
    db_path = Path(config.db_path)
    return {
        "data_dir": without_folders(request, str(Path(config.data_dir).resolve())),
        "database": without_folders(request, str(db_path.resolve())),
        #: The file with its write-ahead log (audit 1029 X17), as About health counts it.
        "database_bytes": routes_debug.db_footprint(db_path)["size_bytes"],
        "backups_dir": without_folders(request, str(backup.backups_dir(config.data_dir).resolve())),
        #: What the folders beside the database weigh (a cached walk,
        #: `diskspace.dir_bytes`): attached files, pictures and the backups
        #: themselves, so "where did my disk go" has an answer in the app.
        "uploads_bytes": diskspace.dir_bytes(Path(config.data_dir) / "uploads"),
        "media_bytes": diskspace.dir_bytes(Path(config.data_dir) / "media"),
        "backups_bytes": diskspace.dir_bytes(Path(config.data_dir) / "backups"),
        #: The optional features' own files (Settings, Packages), so the bar in
        #: Settings, About can show what a feature costs before it is kept.
        "extras_bytes": extras.installed_bytes(),
        "backup_retention_count": _retention(config),
        "backup_retention_min": MIN_RETENTION,
        "backup_retention_max": MAX_RETENTION,
        # ROADMAP.md's onboarding item named this a still-open gap: a
        # data-dir writability check. The database already opening here
        # implies the directory is writable *now*, but a machine can go
        # read-only under it later (a synced folder, a permissions change, a
        # full disk remounted read-only) with nothing in the interface ever
        # saying so until a save silently fails. `os.access` is the same
        # check `_validated_export_dir` below already trusts for the export
        # folder; this is the same question asked of the notebook's own
        # folder instead.
        "data_dir_writable": os.access(config.data_dir, os.W_OK),
        #: **How much room is left, before a save is the thing that says so.**
        #: `data_dir_writable` answers "may the app write here", which stayed
        #: `true` on a disk measured at 100% full (INBOX 266, item 6), so on
        #: its own it is a reassurance the app cannot keep. These two are the
        #: rest of the answer, and the Settings panel warns from them.
        #: `None` when the filesystem cannot be read at all, never a 0 that
        #: would read as "no space left".
        "free_bytes": diskspace.free_bytes(config.data_dir),
        "disk_total_bytes": diskspace.total_bytes(config.data_dir),
        #: The threshold is the server's to decide, not four call sites'.
        "low_space_bytes": diskspace.LOW_SPACE_BYTES,
        "integrity": backup.check_at_boot(db_path),
    }


@router.get("/backups/integrity")
def integrity_at_start() -> dict:
    """The notebook file's check at start (WORLD_CLASS 25e): `ok`, the
    check's words and its time. The page asks once at boot and shows a
    notice only when `ok` is false; the newest backup is the way back."""
    config = deps.get_config()
    result = backup.check_at_boot(Path(config.db_path))
    newest = (backup.list_backups(config.data_dir) or [None])[0]
    result["newest_backup"] = newest["name"] if newest else ""
    return result


@router.get("/backups/summary")
def backup_summary(name: str) -> dict:
    """What a restore would bring back, next to what is here now (audit 1028
    S69), so the confirm names the counts before anything is replaced."""
    config = deps.get_config()
    path = backup.backup_path(name, config.data_dir)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="That backup was not found.")
    return {"backup": backup.notebook_counts(path), "live": backup.notebook_counts(Path(config.db_path))}


def _backup_file(name: str) -> Path:
    path = backup.backup_path(name, deps.get_config().data_dir)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="That backup was not found.")
    return path


@router.get("/backups/notes", dependencies=[Depends(this_computer_only)])
def look_inside(name: str, q: str = Query(default="", max_length=200), session: Session = Depends(get_session)) -> dict:
    """The notes in a backup, searched, with how each stands beside the notebook now."""
    try:
        return backup_notes.look(session, _backup_file(name), q)
    except backup_notes.Unreadable as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _note_in_backup(session: Session, name: str, note_id: int) -> backup_notes.Kept:
    try:
        note = backup_notes.one(session, _backup_file(name), note_id)
    except backup_notes.Unreadable as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if note is None:
        raise HTTPException(status_code=404, detail="That note could not be found in this backup.")
    return note


@router.get("/backups/note", dependencies=[Depends(this_computer_only)])
def read_note_in_backup(name: str, id: int, session: Session = Depends(get_session)) -> dict:  # noqa: A002
    note = _note_in_backup(session, name, id)
    return {"id": note.id, "content": note.content, "category": note.category, "tags": note.tags, "state": note.state, "updated_at": note.updated_at}


class BringBack(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    id: int


@router.post("/backups/note/bring-back", status_code=201, dependencies=[Depends(this_computer_only)])
def bring_note_back(body: BringBack, session: Session = Depends(get_session)) -> dict:
    """One note of a backup as a new note, whatever is here now left as it is. Undo is the bin,
    as for any note just made."""
    note = _note_in_backup(session, body.name, body.id)
    asked = EntryCreate(
        content=backup_notes.copy_text(note), category=note.category or manager.UNCATEGORISED, tags=note.tags,
        private=True if note.is_private else None, from_note_id=note.here,
    )
    try:
        made = capture.create(session, asked)
    except private_space.NeedsKey as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    backup_notes.keep_day(session, made.entry, note)
    capture.start_background(made)
    return {"id": made.entry.id}


@router.get("/backups")
def list_backups(elsewhere: bool = False) -> list[dict]:
    # Unchanged shape (a plain list): `keep`/the retention bounds live on
    # GET /storage instead, which already answers "what does this app keep
    # on disk and where," rather than reshaping an endpoint existing callers
    # (including this app's own tests) already treat as one.
    #: `elsewhere`: the copies only the second folder holds too, for replacing older backups.
    data_dir = deps.get_config().data_dir
    return backup.list_backups(data_dir) + (backup_tidy.only_elsewhere(data_dir) if elsewhere else [])


@router.post("/backups", status_code=201)
def backup_now(request: Request, session: Session = Depends(get_session)) -> dict:
    """A backup on request. One from another device is kept apart from the person's own and only a few are
    kept: a phone cannot delete a backup, so making more must not delete one either (audit w-security-1222)."""
    if not is_another_device(request):
        return _take_backup(session, "manual")
    with _DEVICE_TURN:
        if not backup_records.device_may_make_one(backup.backup_files(deps.get_config().data_dir)):
            raise HTTPException(
                status_code=429,
                detail="Other devices have made three backups today. Make the next one on the computer Tessellate runs on.",
            )
        return _take_backup(session, "device")


def _take_backup(session: Session, origin: str) -> dict:
    config = deps.get_config()
    #: A disk that is full, read-only or has a file where the backups folder
    #: should be is the person's to fix, so it is said in words (a 507 the
    #: toast shows as written) rather than the bare "Internal error" a raised
    #: OSError became. `job_run` has already recorded the failure by the time
    #: this catches it, so the last-run line says the same thing.
    try:
        with jobruns.job_run("backup", origin="you") as run:
            path = backup.backup_now(config.db_path, config.data_dir, _retention(config), run, origin=origin)
            run.result = f"saved {path.name}"
    except OSError as exc:
        raise HTTPException(
            status_code=507,
            detail=f"Couldn't save the backup: {exc.strerror or 'the disk refused the write'}.",
        ) from exc
    manager.log_action(session, "backed_up", "data", detail=path.name)
    session.commit()
    return {"name": path.name}


@router.put("/backups/retention", dependencies=[Depends(this_computer_only)])
def set_retention(body: RetentionBody) -> dict:
    """How many backups to keep. The number is saved at once and every later backup
    obeys it; backups already past it are deleted only with `confirm` (L-general-644:
    a spinner click used to delete one, `keep: 1` deleted five). Without it the reply
    says how many would go (`would_remove`)."""
    config = deps.get_config()
    config.set_preference("backup_retention_count", body.keep)
    stale = len(backup_records.past_keep(backup.backup_files(config.data_dir), body.keep))
    if not body.confirm:
        return {"keep": body.keep, "removed": 0, "would_remove": stale}
    return {"keep": body.keep, "removed": backup.prune(config.data_dir, body.keep), "would_remove": 0}


#: How long a restore waits for a running background job to finish.
RESTORE_JOB_WAIT_SECONDS = 20.0


@contextlib.contextmanager
def _jobs_held(request: Request) -> Iterator[None]:
    """The database file is swapped with no background job running (audit
    1028 K19: a filing or embedding job still writing went to the old file,
    or failed on the disposed engine) and no request holding a session (audit
    1031 BK5). Jobs queued meanwhile run on the restored notebook, requests
    that arrive meanwhile wait. One still running after the wait refuses the
    restore, and the live notebook is untouched."""
    with jobs.pool().held(deadline=RESTORE_JOB_WAIT_SECONDS) as idle:
        if not idle:
            raise HTTPException(
                status_code=409,
                detail="A background job is still running. Stop it in Tasks, or try again when it ends.",
            )
        #: Then the requests in flight (audit 1031 BK5): new ones wait at
        #: `get_session`, and the file is swapped once the running ones are done.
        with deps.drained(deadline=RESTORE_JOB_WAIT_SECONDS, own=request) as quiet:
            if not quiet:
                raise HTTPException(
                    status_code=409,
                    detail="Another request is still running. Try the restore again in a moment.",
                )
            yield


def _which_file(path: Path) -> tuple[int, int] | None:
    """The file at `path` as itself, not its name: another one after a swap."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_ino, stat.st_mtime_ns


@contextlib.contextmanager
def _notebook_replaced(request: Request) -> Iterator[None]:
    """The live database closed for the length of a restore, and reopened after.

    SEC-07: the restored file has its own vault row (and maybe its own
    password), so every session ends and the key in memory is dropped; the app
    shows the lock screen and the password unwraps the restored key. That
    happens here, the moment the file is another one, so nothing that fails
    later can leave the old key sealing notes the restored vault never opens."""
    config = deps.get_config()
    with _jobs_held(request):
        # Every connection must be closed while the file is replaced, and no
        # chat step left inside a query (core/stream_steps.py).
        stream_steps.drain()
        deps.get_db().engine.dispose()
        before = _which_file(config.db_path)
        try:
            yield
        finally:
            try:
                if _which_file(config.db_path) != before:
                    routes_auth.end_every_session()
                    sync_state.restored(config.data_dir)  # what the backup lacks was not deleted here
            finally:
                deps.reload_db()
        jobruns.mark_interrupted(restored=True)


def _recheck_data_folder() -> None:
    """The data folder's check again, on the notebook just restored: the
    start's report was about the file it replaced (INBOX 1573)."""
    selfcheck.forget_offer()
    session = deps.get_db().session()
    try:
        selfcheck.run(deps.get_config(), session)
    except Exception:  # noqa: BLE001  # a report must not fail a restore that worked
        logging.getLogger(__name__).warning("the data folder check after a restore did not run", exc_info=True)
    finally:
        session.close()


class RestoreBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@router.post("/backups/restore", dependencies=[Depends(this_computer_only)])
def restore_backup(body: RestoreBody, request: Request) -> dict:
    """Swap the live database for a backup. A safety snapshot of the
    current state is taken first, so a restore is itself undoable."""
    config = deps.get_config()
    try:
        with _notebook_replaced(request):
            backup.restore_backup(body.name, config.db_path, config.data_dir, _retention(config))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        # A backup that is damaged or empty: the live database was not touched
        # (restore_backup checks a temp copy first), and the sentence is the
        # one that function wrote for the person.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session = deps.get_db().session()
    try:
        manager.log_action(session, "restored", "data", detail=body.name)
        session.commit()
    finally:
        session.close()
    _recheck_data_folder()
    return {"restored": body.name, "signed_out": True}


@router.post("/backups/replace", dependencies=[Depends(this_computer_only)])
def replace_backups(body: ReplaceBody, session: Session = Depends(get_session)) -> dict:
    """Older backups swapped for a fresh one: a copy made before a note was made
    private holds its text. The new backup is taken and checked first, so a
    failure deletes nothing."""
    fresh = _take_backup(session, "manual")["name"]
    data_dir = deps.get_config().data_dir
    deleted, kept_elsewhere = backup_tidy.delete_named(data_dir, body.names, fresh)
    return {"name": fresh, "deleted": deleted, "kept_elsewhere": kept_elsewhere}


#: `:path`, so a name with a slash reaches the handler and is "not found" as on
#: every other spelling, not a 405 from no route (audit 1031 BK9).
@router.delete("/backups/{name:path}", dependencies=[Depends(this_computer_only)])  # the way back from what a phone did
def delete_backup(name: str) -> dict:
    # Only a file inside backups/ dies; a name that reaches outside is "not found".
    path = backup.backup_path(name, deps.get_config().data_dir)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="That backup could not be found.")
    path.unlink()
    backup.forget_record(path)
    return {"deleted": name}


#: The shortest password a sealed file takes. It is the only thing between the
#: file and anyone who finds it, and the key derivation is slow on purpose, so
#: this is a floor against a one-word guess, not a policy.
MIN_BUNDLE_PASSWORD = 8


class BundleBody(BaseModel):
    password: str | None = Field(default=None, max_length=200)


def _unlink_quietly(*paths: str) -> None:
    for path in paths:
        try:
            os.remove(path)
        except OSError:
            pass  # never written, or already gone: nothing to clean up


@router.post("/backups/bundle")
def export_bundle(body: BundleBody, background_tasks: BackgroundTasks, session: Session = Depends(get_session)):
    """The whole notebook as one file: a zip, or with a password a `.mmenc`
    sealed with it (BACKLOG 115 row 10). A POST so the password is in the
    body, not a URL that lands in a log."""
    password = body.password or None
    if password is not None and len(password) < MIN_BUNDLE_PASSWORD:
        raise HTTPException(
            status_code=422,
            detail=f"Use a password of at least {MIN_BUNDLE_PASSWORD} characters, or leave it empty for a plain zip.",
        )
    config = deps.get_config()
    zip_fd, zip_path = tempfile.mkstemp(suffix=".zip", prefix="memorymap_bundle_")
    os.close(zip_fd)
    sealed_path = ""
    try:
        backup_bundle.build_zip(config.data_dir, config.db_path, Path(zip_path))
        served = zip_path
        if password is not None:
            sealed_fd, sealed_path = tempfile.mkstemp(suffix=".mmenc", prefix="memorymap_bundle_")
            os.close(sealed_fd)
            backup_bundle.encrypt_file(Path(zip_path), Path(sealed_path), password)
            served = sealed_path
    except OSError as exc:
        _unlink_quietly(zip_path, sealed_path)
        raise HTTPException(
            status_code=507,
            detail=f"Couldn't write the backup: {exc.strerror or 'the disk refused the write'}.",
        ) from exc
    background_tasks.add_task(_unlink_quietly, zip_path, sealed_path)
    manager.log_action(session, "backed_up", "data", detail="full backup file" + (" (encrypted)" if password else ""))
    session.commit()
    sealed = password is not None
    return FileResponse(
        served,
        media_type="application/octet-stream" if sealed else "application/zip",
        filename="tessellate-backup.mmenc" if sealed else "tessellate-backup.zip",
        background=background_tasks,
    )


@router.post("/backups/bundle/restore", dependencies=[Depends(this_computer_only)])
def restore_bundle(request: Request, file: UploadFile = File(...), password: str = Form(default="")) -> dict:
    """Replace the notebook with the one in an uploaded full backup, a zip or
    a `.mmenc` with its password. Everything is checked before the live
    notebook is touched; a safety snapshot is taken first, so this is itself
    undoable from the backups list."""
    config = deps.get_config()
    in_fd, upload_path = tempfile.mkstemp(suffix=".upload", prefix="memorymap_import_")
    zip_path = ""
    try:
        with os.fdopen(in_fd, "wb") as sink:
            shutil.copyfileobj(file.file, sink, length=backup_bundle.CHUNK_BYTES)
        try:
            if backup_bundle.is_sealed(Path(upload_path)):
                if not password:
                    raise backup_bundle.BundleError(
                        "This file is encrypted. Enter the password it was saved with."
                    )
                zip_fd, zip_path = tempfile.mkstemp(suffix=".zip", prefix="memorymap_import_")
                os.close(zip_fd)
                backup_bundle.decrypt_file(Path(upload_path), Path(zip_path), password)
                archive = Path(zip_path)
            else:
                archive = Path(upload_path)
            with _notebook_replaced(request):
                result = backup_bundle.restore_zip(archive, config.db_path, config.data_dir, _retention(config))
        except (backup_bundle.BundleError, ValueError) as exc:
            # BundleError is ValueError: the sentence is the one the module
            # wrote for the person, and the live notebook was not touched.
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except OSError as exc:
            raise HTTPException(
                status_code=507,
                detail=f"Couldn't read the backup: {exc.strerror or 'the disk refused the write'}.",
            ) from exc
    finally:
        _unlink_quietly(upload_path, zip_path)
    # The settings the zip carried (Audit 2026-10-10, item 1), merged over the
    # live ones: a key the zip lacks keeps its value here.
    # SEC-A1: each one through the checks `PUT /preferences` applies; a value
    # that fails is dropped and only its key name is logged.
    from tessellate.api import routes_settings

    kept, dropped = routes_settings.checked_restored_preferences(result.get("preferences") or {})
    if dropped:
        logging.getLogger(__name__).warning("A restored backup's settings were dropped: %s", ", ".join(sorted(dropped)))
    config.merge_preferences(kept)
    session = deps.get_db().session()
    try:
        manager.log_action(session, "restored", "data", detail="full backup file")
        session.commit()
    finally:
        session.close()
    _recheck_data_folder()
    return {"restored": True, "files": result["files"], "skipped": result["skipped"], "signed_out": True}
