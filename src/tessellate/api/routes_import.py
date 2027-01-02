"""`POST /import/app`: notes from Notion, Obsidian, Evernote or Apple Notes
(WORLD_CLASS_PLAN H6, row 25). The readers and the writer are
`entry/app_import.py`; this is the door, the size caps and the job line.

Two calls, the preview step (INBOX 1520): `dry_run=1` reads and lists what
would come in and writes nothing; the run then carries the keys the person
unticked as `exclude`. The answer carries the ids so the toast's Undo can bin
exactly these notes.
"""

from __future__ import annotations

import os
import re
import secrets
import shutil
import tempfile
import threading
import time
import zipfile
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any, BinaryIO, Callable, Coroutine, Iterable, Iterator

import contextlib
import json

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.formparsers import MultiPartException

from tessellate.api import import_resume, import_undo, library_clip, vault_whole
from tessellate.core import activity, deps, jobruns, limits, run_about
from tessellate.core.atomic_io import atomic_write_text
from tessellate.core.deps import get_session
from tessellate.entry import app_import, dir_import, export_folder, filing_background, import_report, importer, manager, provenance
from tessellate.entry.cleantext import import_path
from tessellate.entry.made_rows import MadeRows

#: Files in one request: a vault picked as a folder is many files.
MAX_FILES = limits.IMPORT_FILES
#: Notes embedded and committed per call after an import (was one commit per note, L508).
EMBED_BATCH_NOTES = 100
#: **Files sent in parts** (L-world-class-891): a 5,000-file vault was one
#: multipart body the page took 1.4s to build, twice (preview, then import).
#: Parts land in `data_dir/import-batches/<id>/` and the import reads them all
#: at once, so an Obsidian `[[link]]` resolves across parts. A batch left
#: behind (a closed tab) goes when the next one opens, a day on.
BATCH_DIR = "import-batches"
BATCH_KEEP_SECONDS = 24 * 3600
_BATCH_ID = re.compile(r"[0-9a-f]{32}")
_BATCH_LOCK = threading.Lock()


class _ManyFilesRoute(APIRoute):
    """Parses a multipart body with this import's own file cap before FastAPI
    reads it (L-world-class-411). Starlette refuses more than 1,000 file parts
    by default, so a folder of 5,000 notes got "Too many files" before
    `MAX_FILES` was read. The form is cached on the request, so FastAPI's own
    `request.form()` returns this one; one over the cap is let through so
    `_received` refuses it in the import's own words."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            if request.headers.get("content-type", "").startswith("multipart/form-data"):
                #: More than one over is refused by the parser: still in the import's words, not a bare 400.
                try:
                    await request.form(max_files=MAX_FILES + 1)
                except (MultiPartException, StarletteHTTPException) as exc:
                    if "files" not in str(getattr(exc, "detail", None) or getattr(exc, "message", exc)).lower():
                        raise
                    raise HTTPException(status_code=422, detail=f"More files at once than one import takes ({MAX_FILES}).") from exc
            return await handler(request)

        return handle


router = APIRouter(tags=["import"], route_class=_ManyFilesRoute)


def _too_big(total: int, source: str) -> None:
    """200 MB for an export read whole. A Tessellate folder or a vault holds every picture, and only its
    words are held in memory (`app_import.expand`, which caps those), so the disk is its limit (`app_guards`)."""
    if source not in app_import.WAIT_ON_DISK and total > app_import.MAX_ARCHIVE_BYTES:
        raise HTTPException(status_code=413, detail=f"That export is larger than {app_import.MAX_ARCHIVE_BYTES // (1024 * 1024)} MB.")


def _received(files: list[UploadFile], source: str = "") -> list[tuple[str, BinaryIO]]:
    """The uploads as the spooled files Starlette already wrote (K34): sized
    by seeking, never read whole here; `app_import.expand` opens a zip from
    the file and reads one member at a time."""
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=422, detail=f"{len(files)} files at once is more than one import takes ({MAX_FILES}).")
    raw: list[tuple[str, BinaryIO]] = []
    total = 0
    for upload in files:
        total += app_import.size_of(upload.file)
        _too_big(total, source)
        raw.append((upload.filename or "note", upload.file))
    return raw


def _batch(batch_id: str) -> Path:
    """The staging folder of a batch; an id that is not one is the same 404 as a gone one.
    The folder returned is the one listed on disk, never a path built from the id."""
    root = Path(deps.get_config().data_dir) / BATCH_DIR
    if _BATCH_ID.fullmatch(batch_id) and root.is_dir():
        for folder in root.iterdir():
            if folder.name == batch_id and folder.is_dir():
                return folder
    raise HTTPException(status_code=404, detail="That import is no longer waiting. Choose the files again.")


def _batch_list(folder: Path) -> list[list]:
    return json.loads((folder / "files.json").read_text(encoding="utf-8"))


@router.post("/import/app/batches", status_code=201)
def open_batch() -> dict:
    """A new batch, after clearing any left a day ago."""
    root = Path(deps.get_config().data_dir) / BATCH_DIR
    root.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - BATCH_KEEP_SECONDS
    for old in root.iterdir():
        if old.is_dir() and old.stat().st_mtime < cutoff:
            shutil.rmtree(old, ignore_errors=True)
    batch_id = secrets.token_hex(16)
    (root / batch_id).mkdir()
    (root / batch_id / "files.json").write_text("[]", encoding="utf-8")
    return {"batch": batch_id}


@router.post("/import/app/batches/{batch_id}")
def add_to_batch(batch_id: str, files: list[UploadFile], source: str = "") -> dict:
    """One part: its files are copied to the batch in order, held to the same
    caps as one request (`MAX_FILES`, `_too_big`) over every part."""
    folder = _batch(batch_id)
    with _BATCH_LOCK:
        staged = _batch_list(folder)
        if len(staged) + len(files) > MAX_FILES:
            raise HTTPException(status_code=422, detail=f"{len(staged) + len(files)} files at once is more than one import takes ({MAX_FILES}).")
        total = sum(size for _, size in staged)
        for upload in files:
            size = app_import.size_of(upload.file)
            total += size
            _too_big(total, source)
            with open(folder / str(len(staged)), "wb") as out:
                shutil.copyfileobj(upload.file, out)
            staged.append([upload.filename or "note", size])
        atomic_write_text(folder / "files.json", json.dumps(staged))
    return {"files": len(staged)}


@router.delete("/import/app/batches/{batch_id}", status_code=204)
def drop_batch(batch_id: str) -> Response:
    """The preview's Cancel: nothing was imported, so nothing is kept."""
    shutil.rmtree(_batch(batch_id), ignore_errors=True)
    return Response(status_code=204)


def _progress(run: jobruns.Run, job: activity.Job) -> export_folder.Progress:
    """The writer's reports, to both lines: the Background jobs record and
    the Activity row with its Stop."""

    def step(done: int, total: int) -> None:
        run.step(done, total, "Writing notes")
        job.update(done, total, f"{done} of {total} notes")

    return export_folder.Progress(stopped=lambda: job.stopped, step=step)


def _boards(made: list) -> list[int]:
    """A notebook folder's boards, which come in with its notes and are counted in `imported` with them."""
    return [entry.id for entry in made if entry.is_board]


def _summary(written: dict, label: str) -> str:
    made = written["imported"]
    return f"Imported {made} note{'' if made == 1 else 's'} from {label}" + (
        f", {written['already']} already here" if written["already"] else "") + (
        f", {written['attachments']} file{'' if written['attachments'] == 1 else 's'} kept" if written.get("attachments") else "")


def _excluded(text: str) -> set[str]:
    try:
        return importer.unticked(text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="The list of notes to leave out could not be read.") from exc


@router.post("/import/markdown/preview")
def preview_markdown_zip(files: list[UploadFile], session: Session = Depends(get_session)) -> dict:
    """The notes in the picked zips, for the preview: the browser reads a loose .md itself, a zip it cannot."""
    if importer.is_vault(files) or app_import.own_source("obsidian", [(f.filename or "", f.file) for f in files]) == "memorymap":
        return {"vault": True, "notes": [], "more": 0, "skipped": []}
    rows, more, skipped = [], 0, []
    known, kept_in = dir_import.already_imported(session), importer.folders(files)
    try:
        for name, text, refusal, key in importer.markdown_files(files, dir_import.MAX_IMPORT_BYTES):
            meta, body = ({}, "") if refusal else dir_import.parse_frontmatter(text)
            if not body.strip():
                skipped.append(f"{name}: {refusal or 'empty'}")
            elif len(rows) >= importer.PREVIEW_ROWS:
                more += 1
            else:
                already = dir_import.already_in(session, known, meta, body, import_path(name, "imported.md"))
                rows.append(importer.preview_row(key, name, body, already, "" if meta.get("category") else kept_in.get(name, "")))
    except importer.TooManyNotes as exc:
        raise HTTPException(status_code=422, detail=importer.too_many(exc.count)) from None
    return _worded({"notes": rows, "more": more, "skipped": skipped[:50]})


def _refuse_open_private_while_locked(source: str, notes: list) -> None:
    """A Tessellate folder exported unlocked carries its private notes readable,
    flagged `is_private`. Written while this notebook's private notes are locked
    there is no key to seal them with, and they landed as ordinary notes, words
    open and indexed (sm-1111 row 8). Refused before a note is made; sealed ones
    (exported locked) are fine, they stay sealed."""
    from tessellate.core import vault

    if vault.key() is not None:
        return
    if any((n.record or {}).get("is_private") and not (n.record or {}).get("sealed") for n in notes):
        raise HTTPException(status_code=409, detail="Some of these notes are private. Unlock private notes, then import again.")


#: Files dropped on the page go through the Obsidian reader, but the job
#: names what the person did, not the reader (L-general-477).
DROPPED_LABEL = "dropped files"


def _turn(dry_run: bool) -> contextlib.AbstractContextManager:
    """One import writes at a time: two windows sending the same vault would each find nothing already here."""
    return contextlib.nullcontext() if dry_run else importer.WRITING


@router.post("/import/app", status_code=201)
def import_app(
    response: Response,
    files: list[UploadFile] = File(default_factory=list),
    source: str = Query(pattern=f"^({'|'.join(app_import.SOURCES)})$"),
    dry_run: bool = Query(False),
    batch: str = Query(""),
    dropped: bool = Query(False),
    folders: bool = Query(True),
    loose: bool = Query(True),
    update: bool = Query(True),
    exclude: str = Form(""),
    session: Session = Depends(get_session),
) -> dict:
    """Read, write, and keep a report. The write is a job with progress and
    Stop (decision 70): Stop ends it at the next note and every note made
    before then stays: the writer commits every hundred notes and at a stop,
    and the embeddings are stored and committed in batches (L508). With
    `batch` the files are the ones its parts staged; the import (not the
    preview) clears them. `folders=0` leaves the folders the notes were kept in
    out of it: they are filed by their words instead (L-general-4632).
    `loose=0` leaves a vault's files no note points at where they are;
    `update=0` brings an edited page of this notebook's own folder in beside its note."""
    left_out = _excluded(exclude)
    label = DROPPED_LABEL if dropped else None
    if not batch:
        source = app_import.own_source(source, ((upload.filename or "", upload.file) for upload in files))
        received = _received(files, source)
        with _turn(dry_run):
            return _import(received, response, source, dry_run, left_out, session, count=len(received), label=label, folders=folders, loose=loose and not dropped, update=update)
    if files:
        raise HTTPException(status_code=422, detail="Send the files in the batch or in this request, not both.")
    folder = _batch(batch)
    peek = _staged_files(folder, [name for name, _ in _batch_list(folder)])
    source = app_import.own_source(source, peek)
    peek.close()
    asked = {"source": source, "exclude": sorted(left_out), "label": label or provenance.APP_LABELS[source], "folders": folders,
             "loose": loose and not dropped, "update": update}
    if dry_run:
        return run_staged(folder, asked, session, response, dry_run=True)
    mark = import_resume.started(folder, session, asked)
    try:
        return run_staged(folder, mark, session, response)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def run_staged(folder: Path, asked: dict, session: Session, response: Response, dry_run: bool = False) -> dict:
    """A staged batch's import: the request's own, and the one a start finishes (`tries` is past 0 then)."""
    names = [name for name, _ in _batch_list(folder)]
    staged = _staged_files(folder, names)
    try:
        with _turn(dry_run):
            return _import(staged, response, asked["source"], dry_run, set(asked["exclude"]), session, count=len(names), label=asked["label"],
                           folders=asked["folders"], loose=asked["loose"], update=asked["update"], mark=(folder, asked) if not dry_run else None)
    finally:
        staged.close()  # closes the one file still open if the read stopped part way


def finish_left() -> None:
    """After the first unlock: the imports the last run was closed in the middle of."""
    import_resume.finish_left(Path(deps.get_config().data_dir) / BATCH_DIR, run_staged, report_of_part)


def report_of_part(folder: Path, asked: dict, session: Session, why: Exception) -> str | None:
    """Of an import that a start could not finish: what it had written by then, by its journal."""
    rows = MadeRows(session, folder / import_resume.JOURNAL)
    return _report_of_part(session, rows, asked["source"], asked["label"], len(_batch_list(folder)), why, resumed=True)


@contextlib.contextmanager
def _said_if_it_fails(session: Session, run, rows: MadeRows, source: str, label: str, count: int) -> Iterator[None]:  # noqa: ANN001
    """Not for one a start goes on with: that is not over yet (`import_resume.finish_left`)."""
    try:
        yield
    except Exception as exc:
        session.rollback()
        part = import_resume.kept_part(lambda why=exc: _report_of_part(session, rows.saved(), source, label, count, why))
        run.about = [[run_about.REPORT, part]] if part else []
        raise


def _report_of_part(session: Session, rows: MadeRows, source: str, label: str, count: int, why: Exception, resumed: bool = False) -> str | None:
    """The report, and with it the Undo, of an import that stopped on an error: what came in before it stays."""
    made = {kind: len(ids) for kind, ids in rows.ids.items()}
    if not any(made.values()):
        return None
    read = app_import.ReadResult(skipped=[f"The rest: {import_resume.said_of(why)}"])
    written = {"imported": made["notes"], "documents": made["documents"], "library": made["media"], "reminders": rows.ids["reminders"]}
    report = import_report.build(source=source, label=label, files=count, read=read, written=written, seconds=0, stopped=True, resumed=resumed)
    report["made"] = import_undo.made(rows, session)
    return import_report.save(deps.get_config().data_dir, report)


@router.get("/import/left")
def imports_left() -> list[dict]:
    """The imports this start found cut off, and how far finishing them is."""
    return import_resume.left()


#: A preview row's opening words.
SNIPPET_CHARS = 140


def _worded(seen: dict) -> dict:
    """A preview whose rows show their first words as the Library does: no marks, its blocks kept apart."""
    for row in seen["notes"]:
        row["snippet"] = library_clip._clip(row["snippet"], SNIPPET_CHARS)  # noqa: SLF001
    return seen


def _importing(label: str) -> str:
    return f"Importing {label}" if label == DROPPED_LABEL else f"Importing from {label}"


def _staged_files(folder: Path, names: list[str]) -> Iterator[tuple[str, BinaryIO]]:
    """One staged file open at a time: the reader takes each in one pass, and
    a 5,000-file vault opened at once passes the descriptor limit."""
    for i, name in enumerate(names):
        with open(folder / str(i), "rb") as fh:
            yield name, fh


def _write_all(session: Session, source: str, read, progress, asked: dict, mark: tuple[Path, dict] | None,  # noqa: ANN001
               rows: MadeRows) -> tuple[dict, list]:
    """Everything the export holds, written: what was made in counts, and its notes. A run finishing one that was cut
    off counts the first run's as its own."""
    uploads, label = deps.get_config().uploads_dir, asked["label"]
    if source == "memorymap":
        unpointed = set() if asked.get("written") else set(rows.earlier["notes"])
        written = export_folder.write(session, read, uploads, progress, unpointed=unpointed, update=asked["update"])
    else:
        written = app_import.write(session, source, read.notes, progress, uploads, "dropped" if label == DROPPED_LABEL else "",
                                   plain=dir_import.by_markdown(session, source, read.notes))
    made = written.pop("entries")
    vault_whole.write(session, source, read.extra, read.skipped, written, loose=asked["loose"], folders=asked["folders"], cut=rows.earlier["notes"][-1:])
    written["boards"] = _boards(made) + (written.get("boards") or [])
    if mark:
        import_resume.written(*mark)
    if asked.get("tries"):
        made = import_resume.with_earlier(session, written, made, rows)
    dir_import.link_imported(session, made, source)
    return written, made


def _import(raw: Iterable[tuple[str, BinaryIO]], response: Response, source: str, dry_run: bool, left_out: set[str],
            session: Session, count: int, label: str | None = None, folders: bool = True, loose: bool = True, update: bool = False,
            mark: tuple[Path, dict] | None = None) -> dict:
    label = label or provenance.APP_LABELS[source]
    t0 = time.perf_counter()
    try:
        read = app_import.read(source, raw, parse_frontmatter=dir_import.parse_frontmatter)
    except app_import.TooBig as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    if dry_run:
        response.status_code = 200  # nothing was made
        plain = dir_import.by_markdown(session, source, read.notes)
        seen = _worded(app_import.preview(session, source, read.notes, plain=plain)) | vault_whole.preview(session, source, read.extra)
        seen["notes"] += seen.pop("rows")
        return {"source": source, "label": label, "found": len(read.notes) + seen["boards"], "skipped": read.skipped[:50], **seen}
    vault_whole.leave_out(read.extra, left_out)
    read.notes = [note if folders else replace(note, hint=None, left_out_of_folders=False) for note in read.notes if note.key not in left_out]
    _refuse_open_private_while_locked(source, read.notes)
    with jobruns.job_run("import", title=_importing(label), origin="you") as run, activity.track(
        "import", _importing(label), ledger=False
    ) as job:
        job.update(0, len(read.notes), f"0 of {len(read.notes)} notes")
        asked = mark[1] if mark else {"label": label, "folders": folders, "loose": loose, "update": update}
        with MadeRows(session, mark[0] / import_resume.JOURNAL if mark else None) as rows:
            with contextlib.nullcontext() if asked.get("tries") else _said_if_it_fails(session, run, rows, source, label, count):
                written, made = _write_all(session, source, read, _progress(run, job), asked, mark, rows)
        #: Before the long search step: the notes are there to be opened and worked on from here.
        for_undo = import_undo.made(rows, session)
        for start in range(0, len(made), EMBED_BATCH_NOTES):
            if job.stopped:  # Stop is honoured between batches; the notes are already kept
                break
            deps.store_quietly_many(session, made[start : start + EMBED_BATCH_NOTES])
        run.result = _summary(written, label)
        if written.get("stopped"):
            run.cancel(run.result)
        report = import_report.build(source=source, label=label, files=count, read=read, written=written,
                                     seconds=time.perf_counter() - t0, stopped=bool(written.get("stopped")), resumed=bool(asked.get("tries")), sealed=app_import.sealed_space(session))
        report["made"] = for_undo
        saved = import_report.save(deps.get_config().data_dir, report)
        run.about = [[run_about.REPORT, saved]]
    manager.log_action(session, "imported", "data", detail=f"{source} x{written['imported']}")
    session.commit()
    if source != "memorymap":  # a notebook folder's notes were filed where they were exported
        filing_background._queue_filing_many(made)  # committed first: the thread reads them
    if written["imported"]:
        deps.mark_index_stale(written["imported"])
    written.pop("idmap", None)
    written.pop("said", None)
    return {**written, "skipped": read.skipped[:50], "source": source, "found": len(read.notes),
            "report": saved, "counts": report["counts"] | report["beside"], "undoable": import_undo.stands(session, report) is not None}


@router.get("/import/reports/{report_id}")
def import_report_page(report_id: str, session: Session = Depends(get_session)) -> dict:
    """One import's report: the counts, every skipped item with its reason, and what its `undo` would take back now."""
    found = import_report.load(deps.get_config().data_dir, report_id)
    if found is None:
        raise HTTPException(status_code=404, detail="That import report is no longer kept.")
    undo = import_undo.stands(session, found)
    return {key: value for key, value in found.items() if key not in ("made", "undone")} | {
        "undo": undo, "others": import_report.others(deps.get_config().data_dir, report_id,
                                                    partial(import_undo.is_undone, session))}


@router.post("/import/reports/{report_id}/undo")
def undo_import(report_id: str, session: Session = Depends(get_session)) -> dict:
    return import_undo.undo(session, report_id)


@router.post("/import/reports/{report_id}/redo")
def redo_import(report_id: str, session: Session = Depends(get_session)) -> dict:
    return import_undo.redo(session, report_id)


@router.get("/export/folder")
def export_notebook_folder(
    background_tasks: BackgroundTasks, session: Session = Depends(get_session), leave_private: bool = False
) -> FileResponse:
    return folder_zip(session, background_tasks, "tessellate-notebook.zip", "folder", leave_private)


def folder_zip(session: Session, background_tasks: BackgroundTasks, filename: str, detail: str, leave_private: bool = False) -> FileResponse:
    """The whole notebook as a markdown folder in a zip (WORLD_CLASS 25b):
    every note with its sidecar and attachments, documents, boards and an
    `index.json`. Written to a temporary file, not memory, because the
    attachments can be large; the file is removed once it is sent."""
    handle, tmp_path = tempfile.mkstemp(suffix=".zip", prefix="memorymap_folder_")
    os.close(handle)
    background_tasks.add_task(lambda: Path(tmp_path).unlink(missing_ok=True))
    uploads_dir = deps.get_config().uploads_dir
    with jobruns.job_run("export", origin="you") as run, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as archive:
        done = export_folder.export(session, uploads_dir, archive, lambda n, total: run.step(n, total, "Writing notes"), leave_private)
        counts = done.manifest["counts"]
        run.result = f"{counts['notes']} notes, {counts['attachments']} attachments, {counts['pictures']} pictures" + (
            f", {counts['missing']} files missing" if counts["missing"] else "")
    manager.log_action(session, "exported", "data", detail=detail)
    session.commit()
    return FileResponse(tmp_path, media_type="application/zip", filename=filename, background=background_tasks)
