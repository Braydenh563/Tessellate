"""Export and import routes of the notebook: backup, JSON, markdown, CSV, folder and document imports.

Split out of routes_settings.py (K24); mounted in app.py beside that module's router.
"""

from __future__ import annotations

import contextlib
import csv
import io
import json
import logging
import os
import re
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate import __version__
from tessellate.core import activity, backup_bundle, deps, jobruns, jobs, logbuffer, parse_guard, paths
from tessellate.core.database import impersonate_workspace, utcnow
from tessellate.core.deps import get_session
from tessellate.repo import memberships, promises
from tessellate.repo import notes as notes_repo
from tessellate.entry import importer, manager
from tessellate.entry import frontmatter_keys, manager_text, manager_wiki, note_file, people
from tessellate.repo import relation_types
from tessellate.api.export_rows import export_rows
from tessellate.api.routes_settings_audit import _csv_safe
from tessellate.entry.cleantext import import_path
from tessellate.entry.dir_import_parts import (  # noqa: F401  # the folder import's parts, by their old names
    _import_root_for, _inside, _PRIVATE, _text_hash, _already_imported, _directory_import_detail, _until_stopped,
    _already_in, _bin_again,
)
from tessellate.api.this_computer import this_computer_only

router = APIRouter(tags=["settings"])


@router.get("/export/backup")
def export_backup(background_tasks: BackgroundTasks):
    import os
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


def build_markdown_export(session: Session, ids: list[int] | None = None, leave_private: bool = False) -> bytes:
    """The zip itself, as bytes, with nothing HTTP about it.

    Lifted out of the route below so `python -m tessellate --export PATH`
    writes exactly the same archive the Settings button downloads, rather
    than a second implementation that drifts. uninstall.sh and
    uninstall.bat call that entry point for `--export`, which is the whole
    point: someone removing the app should be able to take their notes out
    first, from a terminal, with no browser and no running server.

    The audit line is written here rather than in the route so a CLI export
    is recorded too: "where did this zip come from" is the same question
    either way.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        write_markdown_notes(session, ids, archive, leave_private=leave_private)
    return buffer.getvalue()


def write_markdown_notes(session: Session, ids: list[int] | None, archive: zipfile.ZipFile, prefix: str = "", leave_private: bool = False) -> None:
    """The export's .md files written into `archive` under `prefix`, and its
    audit line. The board folder writes them straight into its spool (review
    of #222): it used to build this zip in memory and copy it note by note."""
    _categories, entries, _links = export_rows(session, ("note",), leave_private)  # not a board's stub, an empty note (L-general-660)
    #: A selection (WORLD_CLASS_PLAN 5 item 6, section 8 row 30): the same
    #: files the whole export writes, for these notes only.
    if ids is not None:
        wanted = set(ids)
        entries = [entry for entry in entries if entry.id in wanted]
    for entry, category, words, text in note_file.markdown_files(session, entries):
        folder = "_recycle-bin" if entry.is_deleted else paths.slug(category)
        name = "private" if entry.is_private else paths.slug(words, 30)  # a name shows with the vault locked
        archive.writestr(f"{prefix}{folder}/{entry.id}-{name}.md", text)
    detail = "markdown" if ids is None else f"markdown, {len(entries)} selected"
    manager.log_action(session, "exported", "data", detail=detail)
    session.commit()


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
    head = upload.file.read(_SVG_HEAD_BYTES)
    upload.file.seek(0)
    return bool(magic(head))


#: What may come before an SVG's `<svg`: an XML declaration, comments and a
#: DOCTYPE (review of #222: an editor's file with a BOM, its "Generator"
#: comment or the SVG 1.1 DOCTYPE was refused). Skipped, never trusted: what
#: follows must still be `<svg`.
_SVG_PROLOGUE = re.compile(rb"\s*(?:<\?xml[^>]{0,400}\?>|<!--.{0,4000}?-->|<!DOCTYPE[^>\[]{0,400}(?:\[[^\]]{0,4000}\])?\s*>)", re.S | re.I)
_SVG_HEAD_BYTES = 16 * 1024


def _is_svg(head: bytes) -> bool:
    head = head.removeprefix(b"\xef\xbb\xbf")
    at = 0
    while match := _SVG_PROLOGUE.match(head, at):
        at = match.end()
    return head[at:].lstrip().startswith(b"<svg")


def _is_png(head: bytes) -> bool:
    return head.startswith(b"\x89PNG")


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
    if not _check_upload(svg, BOARD_SVG_MAX, "picture", _is_svg):
        raise HTTPException(status_code=422, detail="That is not an SVG picture.")
    if png is not None:
        if not _check_upload(png, BOARD_PNG_MAX, "PNG", _is_png):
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


MAX_IMPORT_BYTES = 1024 * 1024  # a single markdown note, not a novel
#: `import_markdown` below had a per-file size cap but no cap on how many
#: files one request could carry, each one does its own `create_entry` +
#: `session.commit()`, so a request with an unbounded file count ran
#: unbounded work. Same instinct as `MAX_DOCUMENT_IMPORT_NOTES` just below:
#: a real "import my Obsidian vault" drag-and-drop is at most a few hundred
#: files, so this is generous headroom, not a real-world ceiling.
MAX_IMPORT_FILES = 500


def _exported_created(values: list[str] | None):
    """The `created:` the export wrote, as the naive UTC the database holds,
    or None when it is absent, unreadable, or in the future (a vault from
    elsewhere may use any date format; only a clean past ISO stamp is trusted)."""
    from datetime import datetime, timezone

    if not values:
        return None
    try:
        parsed = datetime.fromisoformat(values[0].strip())
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed if parsed <= clock.utc().replace(tzinfo=None) else None


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """(metadata, content). `category` and `tags` become the note's own
    fields; `created` and `updated` are the export's and are dropped; every
    other key stays at the top of the note as its properties (KG4), lines
    as written, so an imported vault keeps them. Imports must never eat
    someone's text."""
    from tessellate.entry import properties as note_properties

    end = note_properties.block_end(text)
    if not end:
        return {}, text
    found, body = note_properties.split(text)
    meta: dict = {}
    if found.get("category"):
        meta["category"] = found["category"][0]
    if "tags" in found:
        meta["tags"] = [t for t in found["tags"] if t]
    # What this app's own export wrote (audit 2026-10-10, item 1): a note
    # exported and imported again kept its words and lost its date and pin,
    # so the timeline reshuffled to "everything today".
    stamp = _exported_created(found.get("created"))
    if stamp is not None:
        meta["created"] = stamp
    for flag in ("pinned", "private"):
        if (found.get(flag) or [""])[0].lower() == "true":
            meta[flag] = True
    meta.update(frontmatter_keys.exported_memberships(found))
    kept = frontmatter_keys.unexported_lines(text[:end])
    body = body.lstrip("\n")
    if any(line.strip() for line in kept):
        return meta, "---\n" + "\n".join(kept) + "\n---\n" + body
    return meta, body


class ImportDirectoryRequest(BaseModel):
    path: str

def _validated_import_directory(path_value: str) -> Path:
    """The one place `import_directory`'s request path is turned into a
    real, checked filesystem path, both the route and the background job
    it schedules use this, and both pass its *return value* on, never the
    original string.

    CodeQL flags the raw `req.path` reaching file I/O as "uncontrolled
    data used in a path expression", correct about the data flow, but
    this route's whole job is letting the already-authenticated owner of
    this single-user, local-only notebook pick any folder on their own
    machine to import from (the Obsidian-vault-import feature). There is
    no narrower base directory to confine it to without breaking that.
    What this *can* do, and didn't before: reject a null byte outright
    (the one thing no legitimate path contains), confirm the path
    genuinely resolves to an existing directory before anything reads
    from it, and, the part a first pass at this missed, make sure the
    resolved, checked `Path` is what actually gets used downstream rather
    than the original unchecked string living on past this function.
    """
    if not path_value or "\x00" in path_value:
        raise ValueError("Invalid directory path")
    # Normalised with `realpath` and confined by a prefix test before the
    # disk is touched at all: the form CodeQL's path-injection query knows
    # as a guard (a `Path.resolve(strict=True)` first is itself a read of
    # an unchecked path, and `is_relative_to` is not recognised).
    # The guard is spelled out here rather than behind a helper: CodeQL only
    # counts a `startswith` that sits in the same function as the read.
    real = os.path.normpath(os.path.realpath(path_value))
    root = _import_root_for(real)
    if not root or not real.startswith(root):
        raise ValueError("Outside the folders an import may read")
    p = Path(real)
    if not p.is_dir():
        raise ValueError("Invalid directory path")
    # **Inside home or the data folder, judged after `resolve`** (WORLD_CLASS
    # _PLAN §12, S3). "There is no narrower base directory" above was written
    # for the owner at their own keyboard; for anyone holding a token over a
    # network, this route was a read of any folder the server can see. Home
    # is where a vault lives; the data folder is where the app itself puts
    # things. Checked on the resolved path, so a symlink in home that points
    # at `/etc` is judged by where it lands, not by where it sits.
    return p


def _run_directory_import(directory_path: str):
    """The background task: the import, recorded as the last "import" run
    (INBOX 438), because a 202 Accepted answers nobody about how it went."""
    with jobruns.job_run("import", origin="you") as run:
        _import_directory_files(directory_path, run)
    jobs.check_stop()  # the row ends cancelled when Stop cut the walk short


def _vault_file(p: Path, f: Path):
    """(meta, body, relative path) of one vault file, or "oversize" or "empty" when it is skipped."""
    #: `import_markdown` (the upload path just below) has always capped a file at `MAX_IMPORT_BYTES` before
    #: reading it; this path read whole files with no ceiling, so a multi-gigabyte `.md` dropped into the vault
    #: by mistake was read into memory in full. `stat()` first and reuse the same constant, so a directory
    #: import can't be a bigger attack surface than the upload form next to it.
    if f.stat().st_size > MAX_IMPORT_BYTES:
        return "oversize"
    meta, body = _parse_frontmatter(f.read_text(encoding="utf-8"))
    if not body.strip():
        return "empty"
    try:
        relative = f.relative_to(p).as_posix()[:500]
    except ValueError:
        relative = f.name[:500]
    return meta, body, relative


def _note_from_vault_file(session: Session, meta: dict, body: str, relative: str):
    #: **The file's own text, unchanged.** An earlier attempt at this prepended `# <filename>` so the note
    #: would carry its vault name: and three existing tests caught it, rightly: an importer that edits what it
    #: imports is a data-loss bug waiting to be reported, and a note has no separate title, its opening words
    #: *are* its name. The filename is preserved on `source_path` instead, where `find_by_wiki_name` reads it,
    #: so `[[wiki links]]` resolve without a single character of the note changing.
    entry = manager.create_entry(
        session,
        body.strip(),
        category_name=meta.get("category") or manager.UNCATEGORISED,
        tags=meta.get("tags") or [],
        ai_confidence=100 if meta.get("category") else 0,
        commit=False,
    )
    #: Relative to the vault root, never absolute, see `Entry.source_path`. `as_posix` so a vault imported on
    #: Windows and one imported on Linux group identically.
    entry.source_path = relative
    if meta.get("category"):
        entry.user_filed = True  # the file said where it belongs
    frontmatter_keys.keep_exported_state(session, entry, meta)
    #: One commit for the note and what it is known by: a note saved without its path came in twice when the run was
    #: cut off there and done again (L-world-class-922 closed most of that gap, audit 1222 the rest).
    _bin_again(session, entry)
    frontmatter_keys.commit_sealed(session, meta, entry)
    deps.store_quietly(session, entry)
    return entry


def _finish_directory_import(session: Session, run: "jobruns.Run", made: list, n: dict) -> None:
    #: The importer runs as a background task (202 Accepted, no synchronous response), so a skipped file has
    #: nowhere to be reported except this activity-log line: unlike `import_markdown`, which hands its skip
    #: list back in the response body, this is the only place the count and the reason reach anyone. Firing on
    #: `skipped` too, not just `imported`, matters: a directory whose files were all oversize used to leave no
    #: trace at all, imported stayed 0 and the whole run vanished silently.
    _link_imported(session, made)
    if not (n["imported"] or n["skipped"] or n["already"]):
        run.result = "no markdown files found in that folder"
        return
    manager.log_action(session, "imported", "data", detail=_directory_import_detail(n["imported"], n["already"], n["skipped"], n["oversize"], MAX_IMPORT_BYTES))
    session.commit()
    run.result = (
        f"imported {n['imported']} note{'' if n['imported'] == 1 else 's'} from a folder"
        + (f", {n['already']} already in" if n["already"] else "")
        + (f", skipped {n['skipped']}" if n["skipped"] else "")
    )
    #: A whole vault arriving at once is exactly the "large change"
    #: the rebuild suggestion exists for, see `mark_index_stale`.
    if n["imported"] > 0:
        deps.mark_index_stale(n["imported"])


def _import_directory_files(directory_path: str, run: "jobruns.Run"):
    try:
        p = _validated_import_directory(directory_path)
    except ValueError:
        run.fail("That folder is not inside your home folder or the data folder.")
        return
    with deps.get_db().session() as session:
        n = dict.fromkeys(("imported", "skipped", "oversize", "already"), 0)
        made = []
        known = _already_imported(session)
        for f in _until_stopped(p.rglob("*.md")):
            named = f.name
            if not _inside(p, f):
                n["skipped"] += 1
                continue
            try:
                got = _vault_file(p, f)
                if isinstance(got, str):
                    n["skipped"] += 1
                    n["oversize"] += got == "oversize"
                    continue
                meta, body, relative = got
                named = "a private note" if meta.get("private") else f.name  # its name is its words
                #: **Running it again is safe** (SEC-10, audit 2026-10-05): a file whose path in the vault and
                #: whose text are already a note is passed over, so "import again" finishes an import that was
                #: cut off instead of doubling what got in. A note made private since is matched on its path
                #: alone: its text is encrypted, and a second, readable copy is the one thing an import must
                #: never make of it.
                if _already_in(session, known, meta, body, relative):
                    n["already"] += 1
                    continue
                if frontmatter_keys.locked_out(meta):
                    logging.getLogger("tessellate.import").warning("skipped %s", frontmatter_keys.LOCKED_PRIVATE)
                    n["skipped"] += 1
                    continue
                    n["already"] += 1
                    continue
                if frontmatter_keys.locked_out(meta):
                    logging.getLogger("tessellate.import").warning("skipped %s", frontmatter_keys.LOCKED_PRIVATE)
                    n["skipped"] += 1
                    continue
                made.append(_note_from_vault_file(session, meta, body, relative))
                n["imported"] += 1
                known.setdefault(relative, set()).add(_text_hash(body.strip()))
                if n["imported"] % 50 == 0:
                    session.commit()
            except Exception:
                # Counted on the activity line below, and now said: which
                # file, and why. A skip used to be a number with no reason.
                logging.getLogger("tessellate.import").warning(
                    "skipped %s while importing a folder", named, exc_info=True
                )
                n["skipped"] += 1
                #: A failed flush leaves the session refusing every later
                #: statement until it is rolled back, so one bad file used to
                #: end the import for every file after it (SEC-10). Each note
                #: before it is already committed by `create_entry`.
                session.rollback()
        _finish_directory_import(session, run, made, n)

@router.post("/import/directory", status_code=202, dependencies=[Depends(this_computer_only)])
def import_directory(req: ImportDirectoryRequest):
    try:
        p = _validated_import_directory(req.path)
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
        "import", _run_directory_import, canonical_path, name=p.name, dedupe_key=("import", canonical_path)
    )
    return {"status": "started", "path": canonical_path}

@router.post("/import/markdown", status_code=201)

def import_markdown(
    files: list[UploadFile], exclude: str = Form(""), session: Session = Depends(get_session)
) -> dict:
    """Turn uploaded .md files, or a .zip of them, into notes (Obsidian-friendly: the same
    frontmatter the export writes is understood on the way back in). `exclude`: the zip's
    files unticked in the preview."""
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
    with jobruns.job_run("import", origin="you") as run, activity.track("import", "Importing notes", ledger=False) as job:

        def going_on(done: int, total: int) -> bool:
            run.step(done, total, "Writing notes")
            job.update(done, total, f"{done} of {total} notes")
            return not job.stopped

        try:
            result = _import_markdown_files(files, session, made, left_out, going_on)
        except importer.TooManyNotes as exc:
            raise HTTPException(status_code=422, detail=importer.too_many(exc.count)) from None
        except Exception:
            session.rollback()  # what came in stays, joined up; the same files again bring the rest
            _link_imported(session, made)
            raise
        run.result = f"imported {result['imported']} note{'' if result['imported'] == 1 else 's'}" + (
            f", skipped {len(result['skipped'])}" if result["skipped"] else ""
        )
        if result["stopped"]:
            run.cancel(f"stopped: {run.result}")
        job.result = run.result
    return result


def _link_imported(session: Session, entries: list) -> None:
    """Join up the `[[wiki links]]` an import brought in, both ways.

    After every file is a note, so a link to a file later in the same batch
    resolves (`sync_wiki_links` only links names that exist), and
    `resolve_links_to` links notes already here that named one of the new
    ones. Before this, an imported vault had no links at all until each note
    was saved again (tests/test_import_markdown_links.py)."""
    for entry in entries:
        manager_wiki.sync_wiki_links(session, entry)
        manager_wiki.resolve_links_to(session, entry)
        people.sync(session, entry)
    session.commit()


def _import_markdown_files(
    files: list[UploadFile], session: Session, made: list, left_out: set[str] = frozenset(), going_on=lambda done, total: True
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
    known = _already_imported(session)
    already = 0
    stopped = False
    total = importer.how_many(files, left_out)
    for done, (name, text, refusal, _) in enumerate(importer.markdown_files(files, MAX_IMPORT_BYTES, left_out)):
        if not going_on(min(done, total), total):
            stopped = True
            break
        if refusal:
            skipped.append(f"{name}: {refusal}")
            continue
        meta, body = _parse_frontmatter(text)
        if not body.strip():
            skipped.append(f"{name}: empty")
            continue
        #: The path, not the text, see the directory importer above for why
        #: nothing here rewrites the file's own content. A browser sends the
        #: relative path as the filename when the picker was a directory
        #: picker, and the bare name otherwise; both are relative, which is
        #: the only kind stored.
        relative = import_path(name, "imported.md")
        if _already_in(session, known, meta, body, relative):
            already += 1
            continue
        if frontmatter_keys.locked_out(meta):
            skipped.append(f"{name}: {frontmatter_keys.LOCKED_PRIVATE}")
            continue
        entry = _note_from_vault_file(session, meta, body, relative)
        imported += 1
        binned += bool(entry.is_deleted)
        ids.append(entry.id)
        made.append(entry)
        known.setdefault(relative, set()).add(_text_hash(body.strip()))
    _link_imported(session, made)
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
        raise HTTPException(status_code=413, detail="That file is larger than 20 MB.")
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
