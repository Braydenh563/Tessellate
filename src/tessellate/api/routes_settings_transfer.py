"""Export and import routes of the notebook: backup, JSON, markdown, CSV, folder and document imports.

Split out of routes_settings.py (K24); mounted in app.py beside that module's router.
"""

from __future__ import annotations

from tessellate.entry.markdown_export import build_markdown_export, write_markdown_notes

import contextlib
import csv
import io
import json
import logging
import os
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate import __version__
from tessellate.core import activity, backup_bundle, deps, jobruns, jobs, logbuffer, parse_guard, paths
from tessellate.core.database import impersonate_workspace, utcnow
from tessellate.core.deps import get_session
from tessellate.repo import memberships, promises
from tessellate.repo import notes as notes_repo
from tessellate.entry import import_bin, importer, manager
from tessellate.entry import frontmatter_keys, manager_text
from tessellate.repo import relation_types
from tessellate.api import picture_kinds
from tessellate.entry.export_rows import export_rows
from tessellate.api.routes_settings_audit import _csv_safe
from tessellate.entry.cleantext import import_path
from tessellate.entry.dir_import import (
    MAX_IMPORT_BYTES,
    already_imported,
    already_in,
    as_kept,
    link_imported,
    note_from_bin,
    note_from_vault_file,
    parse_frontmatter,
    run_directory_import,
    text_hash,
    validated_import_directory,
)
from tessellate.api.this_computer import this_computer_only

router = APIRouter(tags=["settings"])


@router.get("/export/backup")
def export_backup(background_tasks: BackgroundTasks):
    config = deps.get_config()
    fd, tmp_path = tempfile.mkstemp(suffix=".zip", prefix="memorymap_backup_")
    os.close(fd)

    def cleanup():
        try:
            os.remove(tmp_path)
        except OSError:
            pass  # already gone, or never got written, nothing left to clean up

    background_tasks.add_task(cleanup)
    #: **A snapshot, not the live file** (audit 2026-10-05, ARCH-18): the
    #: database runs in WAL mode, so zipping the main file alone lost what
    #: was saved last (measured, three notes and none of them in the zip,
    #: with `integrity_check` passing). `backup_bundle.build_zip` copies a
    #: consistent whole through SQLite's backup API, and adds `uploads/` to
    #: `media/`. The same zip is what `POST /backups/bundle` seals with a
    #: password and `POST /backups/bundle/restore` reads back.
    backup_bundle.build_zip(config.data_dir, config.db_path, Path(tmp_path))
    return FileResponse(tmp_path, media_type="application/zip", filename="tessellate_backup.zip", background=background_tasks)

@router.get("/export/private")
def export_private_count(
    session: Session = Depends(get_session),
    ids: str = Query(default="", max_length=6000),
    kind: str = "markdown",
    space: str = "",
) -> dict:
    """How many private notes an export would write readable, so the person is asked first."""
    chosen = {int(part) for part in ids.split(",") if part.strip().isdigit()}
    kinds = ("note",) if kind == "markdown" else ("note", "board")  # only Markdown writes no board
    if space in (session.info.get("sealed_workspaces") or ()):
        raise HTTPException(status_code=423, detail="Unlock your private spaces first.")
    with impersonate_workspace(session, space) if space else contextlib.nullcontext():
        return {"count": sum(1 for e in export_rows(session, kinds)[1] if e.is_private and (not chosen or e.id in chosen))}


@router.get("/export/json")
def export_json(session: Session = Depends(get_session), leave_private: bool = False) -> Response:
    categories, entries, links = export_rows(session, leave_private=leave_private)
    payload = {
        "app": "Tessellate",
        "version": __version__,
        "exported_at": utcnow().isoformat(),
        "categories": [{"id": c.id, "name": c.name} for c in categories],
        "entries": [],
        "links": [],
        "private_notes": sum(1 for e in entries if e.is_private),
    }

    category_names = {c.id: c.name for c in categories}
    marked = promises.carried(session)
    also_in, in_groups = memberships.also_in_bulk(session, entries), memberships.groups_bulk(session, [e.id for e in entries])

    for e in entries:
        payload["entries"].append({
            "id": e.id,
            # Exports decrypt while the app is unlocked. An export is for
            # taking your notes elsewhere, and ciphertext with no key is
            # not your notes. (The app's own backups keep private notes
            # encrypted, and since SEC-03 carry none of their words in the
            # search index either: `backup.strip_leftovers`.)
            "content": manager_text.readable_content(e),
            "category": category_names.get(e.category_id, manager.UNCATEGORISED),
            #: Where a person also put it and the groups it is in (L-world-class-172, 173).
            "also_in": also_in.get(e.id, []),
            "groups": in_groups.get(e.id, []),
            "tags": manager.shown_tags(e),
            "promise_marks": [] if e.is_private else marked.get(e.id, []),
            "ai_confidence": e.ai_confidence,
            # Said, so a note decrypted for the export is not mistaken for an
            # ordinary one by whatever reads the file next (SEC-14).
            "is_private": bool(e.is_private),
            "created_at": e.created_at.isoformat(),
            "updated_at": e.updated_at.isoformat(),
            # `is_deleted` is not decoration and not derivable from
            # `deleted_at`: an export is what a re-import reads, and without
            # this flag every note in the recycle bin comes back as a live
            # note. It went missing when this block was rewritten as a loop.
            "is_deleted": e.is_deleted,
            "deleted_at": e.deleted_at.isoformat() if e.deleted_at else None,
            #: A board or map keeps a companion entry the list hides; it is in
            #: the file as a note, so the file says which ones are those (1031
            #: SH8: the file held 210 where the list held 207).
            "is_board": bool(e.is_board),
        })

    payload["links"] = [
        {
            "id": link.id,
            "source_entry_id": link.source_entry_id,
            "target_entry_id": link.target_entry_id,
            # GRAPH_PLAN KG3: a link is its kind, its reason and its
            # properties as much as its two ends.
            "reason": link.reason,
            "link_type": link.link_type,
            "props": link.props,
        }
        for link in links
    ]
    payload["relation_types"] = [
        {k: v for k, v in kind.items() if k != "description"}
        for kind in relation_types.kinds(session).values()
    ]
    manager.log_action(session, "exported", "data", detail="json")
    session.commit()
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=tessellate-export.json", "X-Private-Notes": str(payload["private_notes"])},
    )


@router.get("/export/markdown")
def export_markdown(
    session: Session = Depends(get_session),
    ids: str = Query(default="", max_length=6000, description="Comma-separated note ids; empty for every note"),
    leave_private: bool = False,
) -> Response:
    """A zip of Obsidian-friendly .md files: one file per note, one
    folder per category, YAML frontmatter carrying the metadata. Binned
    notes go under _recycle-bin/, exports never silently drop data. With
    `ids`, only those notes (the Notes selection's Export)."""
    chosen = [int(part) for part in ids.split(",") if part.strip().isdigit()] if ids.strip() else None
    private = 0 if leave_private else sum(1 for e in export_rows(session)[1] if e.is_private and (chosen is None or e.id in chosen))
    headers = {"Content-Disposition": "attachment; filename=tessellate-markdown.zip", "X-Private-Notes": str(private)}
    return Response(
        content=build_markdown_export(session, chosen, leave_private),
        media_type="application/zip",
        headers=headers,
    )


#: A board's picture as uploads, not JSON (review 5907752577): a board with
#: its pictures inlined passes the 16 MB JSON cap (`security.JSON_BODY_BYTES`)
#: and met a 413; an upload keeps the large cap, and the PNG goes as bytes.
BOARD_SVG_MAX = 64 * 1024 * 1024
BOARD_PNG_MAX = 96 * 1024 * 1024


#: The zip spills to disk past this, and the uploads are copied in chunks of
#: `_CHUNK` (review 6008796874, finding 7): read whole, a 64 MB picture and a
#: 96 MB PNG were held as bytes, then again inside an in-memory zip and once
#: more as the response body, over 300 MB at the peak.
_SPOOL_MAX = 4 * 1024 * 1024
_CHUNK = 1024 * 1024


def _upload_size(upload: UploadFile) -> int:
    upload.file.seek(0, os.SEEK_END)
    size = upload.file.tell()
    upload.file.seek(0)
    return size


def _check_upload(upload: UploadFile, limit: int, what: str, magic) -> bool:
    """The cap, then whether the first bytes are the kind asked for, without
    reading the file into memory. The caller names the refusal, a fixed sentence."""
    if _upload_size(upload) > limit:
        raise HTTPException(status_code=413, detail=f"The {what} is too large to export.")
    head = upload.file.read(picture_kinds.HEAD_BYTES)
    upload.file.seek(0)
    return bool(magic(head))


def _copy_into(archive: zipfile.ZipFile, arcname: str, source, *, utf8: bool = False) -> None:
    """One upload into the zip, a chunk at a time. `utf8` checks the text as it
    goes (an SVG that is not UTF-8 is refused, as the whole-file decode did)."""
    import codecs

    decoder = codecs.getincrementaldecoder("utf-8")() if utf8 else None
    with archive.open(arcname, "w") as out:
        while chunk := source.read(_CHUNK):
            if decoder is not None:
                try:
                    decoder.decode(chunk)
                except UnicodeDecodeError:
                    raise HTTPException(status_code=422, detail="That is not an SVG picture.") from None
            out.write(chunk)
    if decoder is not None:
        try:
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            raise HTTPException(status_code=422, detail="That is not an SVG picture.") from None


def build_board_folder(svg, png, slug: str, write_notes=None):  # noqa: ANN001, ANN201
    """The folder's zip in a SpooledTemporaryFile, rewound; the caller closes
    it. `svg` and `png` are readable binary files (PNG may be None);
    `write_notes(archive, prefix)` writes the linked notes into the same zip."""
    spool = tempfile.SpooledTemporaryFile(max_size=_SPOOL_MAX)
    try:
        with zipfile.ZipFile(spool, "w", zipfile.ZIP_DEFLATED) as archive:
            _copy_into(archive, f"{slug}/{slug}.svg", svg, utf8=True)
            if png is not None:
                _copy_into(archive, f"{slug}/{slug}.png", png)
            if write_notes is not None:
                write_notes(archive, f"{slug}/notes/")
    except BaseException:
        spool.close()
        raise
    spool.seek(0)
    return spool


def _stream_and_close(spool):
    try:
        while chunk := spool.read(_CHUNK):
            yield chunk
    finally:
        spool.close()


@router.post("/export/board-folder")
def export_board_folder(
    svg: UploadFile,
    png: UploadFile | None = None,
    name: str = Form(default="", max_length=200),
    ids: str = Form(default="", max_length=60_000),
    session: Session = Depends(get_session),
) -> Response:
    """A board or map as a folder (WORLD_CLASS_PLAN decision 66): its picture
    as SVG and PNG, and every note it links as Markdown, the same files the
    selection's Export writes, under `notes/`. One zip, one folder inside.
    `ids` is the note ids, comma separated; a browser that could not draw a
    PNG sends none and still exports. Built on disk past 4 MB and streamed.
    A private note's file is left out: no board export carries its words."""
    try:
        note_ids = sorted({int(part) for part in ids.split(",") if part.strip()})
    except ValueError:
        raise HTTPException(status_code=422, detail="The note list could not be read.") from None
    if len(note_ids) > 5000:
        raise HTTPException(status_code=422, detail="That is too many notes for one export.")
    if not _check_upload(svg, BOARD_SVG_MAX, "picture", picture_kinds.is_svg):
        raise HTTPException(status_code=422, detail="That is not an SVG picture.")
    if png is not None:
        if not _check_upload(png, BOARD_PNG_MAX, "PNG", picture_kinds.is_png):
            raise HTTPException(status_code=422, detail="The PNG could not be read.")
    private = {entry.id for entry in notes_repo.by_ids(session, note_ids) if entry.is_private}
    note_ids = [i for i in note_ids if i not in private]
    #: The ASCII form: it names the download in a header, which is Latin-1.
    slug = paths.slug(name, 60, ascii_only=True, fallback="board")
    write_notes = (lambda archive, prefix: write_markdown_notes(session, note_ids, archive, prefix)) if note_ids else None
    spool = build_board_folder(svg.file, png.file if png is not None else None, slug, write_notes)
    return StreamingResponse(
        _stream_and_close(spool),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{slug}.zip"'},
    )


#: `import_markdown` below had a per-file size cap but no cap on how many
#: files one request could carry, each one does its own `create_entry` +
#: `session.commit()`, so a request with an unbounded file count ran
#: unbounded work. Same instinct as `MAX_DOCUMENT_IMPORT_NOTES` just below:
#: a real "import my Obsidian vault" drag-and-drop is at most a few hundred
#: files, so this is generous headroom, not a real-world ceiling.
MAX_IMPORT_FILES = 500


class ImportDirectoryRequest(BaseModel):
    path: str

@router.post("/import/directory", status_code=202, dependencies=[Depends(this_computer_only)])
def import_directory(req: ImportDirectoryRequest):
    try:
        p = validated_import_directory(req.path)
    except ValueError:
        raise HTTPException(
            400,
            "Choose a folder that exists inside your home folder or the notebook's data folder.",
        ) from None
    # The validated, resolved path, not req.path, is what the background
    # job and the response both carry from here on.
    canonical_path = str(p)
    # On the pool, not a request task: the job is remembered, so a quit
    # part-way is finished at the next launch (Brief 9). One folder waiting
    # twice is one job.
    jobs.enqueue(
        "import", run_directory_import, canonical_path, name=p.name, dedupe_key=("import", canonical_path)
    )
    return {"status": "started", "path": canonical_path}

@router.post("/import/markdown", status_code=201)

def import_markdown(
    files: list[UploadFile], exclude: str = Form(""), folders: bool = Form(True), session: Session = Depends(get_session)
) -> dict:
    """Turn uploaded .md files, or a .zip of them, into notes (Obsidian-friendly: the same
    frontmatter the export writes is understood on the way back in). `exclude`: the zip's
    files unticked in the preview. `folders`: each note filed under the folder it was kept in."""
    try:
        left_out = importer.unticked(exclude)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="The list of notes to leave out did not read.") from exc
    if len(files) > MAX_IMPORT_FILES:
        raise HTTPException(
            status_code=422,
            detail=f"{len(files)} files at once is more than one import handles "
            f"({MAX_IMPORT_FILES} max): split it into smaller batches.",
        )
    made: list = []
    #: A row in Activity with its count and Stop: a big zip is one request (L-general-3193).
    with importer.WRITING, jobruns.job_run("import", origin="you") as run, activity.track("import", "Importing notes", ledger=False) as job:

        def going_on(done: int, total: int) -> bool:
            run.step(done, total, "Writing notes")
            job.update(done, total, f"{done} of {total} notes")
            return not job.stopped

        try:
            result = _import_markdown_files(files, session, made, left_out, going_on, folders)
        except importer.TooManyNotes as exc:
            raise HTTPException(status_code=422, detail=importer.too_many(exc.count)) from None
        except Exception:
            session.rollback()  # what came in stays, joined up; the same files again bring the rest
            link_imported(session, made)
            raise
        run.result = f"imported {result['imported']} note{'' if result['imported'] == 1 else 's'}" + (
            f", skipped {len(result['skipped'])}" if result["skipped"] else ""
        )
        if result["stopped"]:
            run.cancel(f"stopped: {run.result}")
        job.result = run.result
    return result


def _import_markdown_files(
    files: list[UploadFile], session: Session, made: list, left_out: set[str] = frozenset(), going_on=lambda done, total: True,
    folders: bool = True,
) -> dict:
    """`going_on(done, total)` hears of each file before it is read, and answers False to stop there; what came in
    stays, and the same files again bring the rest."""
    imported = binned = 0
    skipped: list[str] = []
    #: The notes this import made, so the client's Undo can bin exactly
    #: these (INBOX 464 (18): choosing the files starts the import now).
    ids: list[int] = []
    #: **Choosing the same files again adds nothing** (the folder importer's
    #: rule, SEC-10, and the README's promise): a file whose name or path and
    #: whose text are already a note is passed over; an edited one comes in.
    known, waiting = already_imported(session), import_bin.Waiting(session)
    already = 0
    stopped = False
    total, kept_in = importer.how_many(files, left_out), importer.folders(files) if folders else {}
    for done, (name, text, refusal, _) in enumerate(importer.markdown_files(files, MAX_IMPORT_BYTES, left_out)):
        if not going_on(min(done, total), total):
            stopped = True
            break
        if refusal:
            skipped.append(f"{name}: {refusal}")
            continue
        meta, body = parse_frontmatter(text)
        if not body.strip():
            skipped.append(f"{name}: empty")
            continue
        #: The path, not the text, see the directory importer above for why
        #: nothing here rewrites the file's own content. A browser sends the
        #: relative path as the filename when the picker was a directory
        #: picker, and the bare name otherwise; both are relative, which is
        #: the only kind stored.
        relative = import_path(name, "imported.md")
        if already_in(session, known, meta, body, relative):
            already += 1
            continue
        if frontmatter_keys.locked_out(meta):
            skipped.append(f"{name}: {frontmatter_keys.LOCKED_PRIVATE}")
            continue
        entry = note_from_bin(session, waiting, meta, body, relative) or note_from_vault_file(session, meta, body, relative, kept_in.get(name, ""))
        imported += 1
        binned += bool(entry.is_deleted)
        ids.append(entry.id)
        made.append(entry)
        known.setdefault(relative, set()).add(text_hash(as_kept(body)))
    link_imported(session, made)
    detail = f"markdown x{imported}" + (f", {already} already in" if already else "")
    manager.log_action(session, "imported", "data", detail=detail)
    session.commit()
    deps.mark_index_stale(imported)
    return {"imported": imported, "skipped": skipped, "ids": ids, "already": already, "binned": binned, "stopped": stopped}


#: A PDF or slide deck, not a video, well past what a document-conversion
#: library is for.
MAX_DOCUMENT_IMPORT_BYTES = 20 * 1024 * 1024
#: A very long deck splits into one note per slide; a sane ceiling on how
#: many notes one upload can create, the same instinct as `tools.py`'s
#: MAX_PLAN_STEPS: a huge number here is usually a converter emitting one
#: heading per page rather than someone wanting 200 new notes at once.
MAX_DOCUMENT_IMPORT_NOTES = 25


@router.post("/import/document", status_code=201)
def import_document(file: UploadFile, session: Session = Depends(get_session)) -> dict:
    """Turn an uploaded PDF/Word/slide file into one or more notes, via
    markitdown (§37G): the button `core/extras.py`'s `documents` extra
    installed for and had nothing behind, until this.

    One note per top-level heading when the converted markdown has more than
    one (a deck, a document with real chapters); the whole file as one note
    otherwise: `import_markdown`'s "each file becomes a note" for the common
    case, once markitdown has turned it into something with that shape.
    """
    if not importer.can_read(file.filename):
        raise HTTPException(status_code=503, detail=importer.INSTALL_HINT)

    data = file.file.read(MAX_DOCUMENT_IMPORT_BYTES + 1)
    if len(data) > MAX_DOCUMENT_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"That file is larger than {MAX_DOCUMENT_IMPORT_BYTES // (1024 * 1024)} MB.")
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty.")

    suffix = Path(file.filename or "document").suffix[:12] or ".txt"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as saved:
        saved.write(data)
        saved.flush()
        try:
            text = importer.convert_to_markdown(Path(saved.name))
        except parse_guard.ParseStopped as exc:
            #: The reader's child hung, crashed or ran out of memory (L-world-class-321; the log says which).
            name = logbuffer.safe_value(file.filename or "that file", 80)
            jobruns.note_finished(
                "import", "failed", f"Couldn't read {name}. Reading it was stopped: it may be damaged."
            )
            raise HTTPException(
                status_code=422,
                detail="Reading that file was stopped because it took too long, needed too much "
                "memory or broke the reader. It may be damaged.",
            ) from exc
        except Exception as exc:  # a file markitdown can't parse must not 500
            #: Background jobs shows this row to a person, so it is a plain
            #: sentence with the file's name; the converter's own words (a
            #: path, a library's message) stay in the log with the traceback
            #: (final scan, item 5).
            jobruns.note_finished(
                "import",
                "failed",
                f"Couldn't read {logbuffer.safe_value(file.filename or 'that file', 80)}. "
                "It may be damaged or in a format that can't be converted.",
            )
            logging.getLogger("tessellate.import").warning(
                "couldn't convert %s", logbuffer.safe_value(file.filename, 80), exc_info=True
            )
            raise HTTPException(
                status_code=422,
                detail="Couldn't read that file. It may be damaged or in a format that can't be converted.",
            ) from exc

    all_sections = importer.split_into_sections(text)
    if not all_sections:
        jobruns.note_finished(
            "import", "failed", f"{file.filename or 'That file'} had no readable text in it"
        )
        raise HTTPException(
            status_code=422, detail="That file had no readable text in it."
        )
    sections = all_sections[:MAX_DOCUMENT_IMPORT_NOTES]

    with jobruns.job_run("import", origin="you") as run:
        ids = _create_document_notes(session, sections, Path(file.filename or "document").name)
        imported = len(ids)
        run.result = f"imported {imported} note{'' if imported == 1 else 's'} from {file.filename or 'a document'}"
    manager.log_action(
        session, "imported", "data", detail=f"document x{imported} ({file.filename})"
    )
    session.commit()
    return {
        "imported": imported,
        "truncated": len(all_sections) > len(sections),
        "filename": file.filename,
        "ids": ids,
    }


def _create_document_notes(session: Session, sections: list[str], source_name: str = "") -> list[int]:
    """The ids of the notes made, one per section (the client's Undo bins
    exactly these). Each keeps the file's name as its `source_path`, as the
    other importers do, which is also what marks it as text from outside for
    the agent's injection guard (SEC-02)."""
    ids: list[int] = []
    for section in sections:
        entry = manager.create_entry(
            session,
            section,
            category_name="Imports",
            tags=["imported"],
            ai_confidence=100,
        )
        entry.user_filed = True  # this file said where it came from, not the janitor
        entry.source_path = import_path(source_name, "document")
        session.commit()
        deps.store_quietly(session, entry)
        ids.append(entry.id)
    return ids


# web search (routes_websearch.py) and backups (routes_backups.py) moved out

@router.get("/export/csv")
def export_csv(session: Session = Depends(get_session), leave_private: bool = False) -> Response:
    _categories, entries, _links = export_rows(session, leave_private=leave_private)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["id", "content", "category", "tags", "ai_confidence", "created_at", "is_deleted", "also_in", "groups"]
    )

    category_names = manager.bulk_category_names(session, entries)
    also_in, in_groups = memberships.also_in_bulk(session, entries), memberships.groups_bulk(session, [e.id for e in entries])
    
    for e in entries:  # every cell through the formula guard (L-ui-modernisation-416)
        writer.writerow(
            [_csv_safe(cell) for cell in [
                e.id,
                manager_text.readable_content(e),
                category_names.get(e.category_id, manager.UNCATEGORISED),
                "|".join(manager.shown_tags(e)),
                e.ai_confidence,
                e.created_at.isoformat(),
                e.is_deleted,
                "|".join(also_in.get(e.id, [])),
                "|".join(in_groups.get(e.id, [])),
            ]]
        )
    manager.log_action(session, "exported", "data", detail="csv")
    session.commit()
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=tessellate-export.csv"},
    )
