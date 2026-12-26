"""File routes for the exports folder, media renames and captions, saving a picture to the library and reading a picture: the rest of the files routes.

Moved out of `routes_files.py` whole (L-world-class-914, a pure move); `routes_files.router` includes this module's router, so the paths and the gate (`ROUTER_ROWS`) are the ones they had. Names tests patch on `routes_files` are read through it (`_base`).
"""

from __future__ import annotations

import base64
import binascii
import os
from datetime import datetime
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from tessellate.core import clock
from tessellate.ai import captioning
from tessellate.api import bounds, paging
from tessellate.api.downloads import unsealed
from tessellate.api.this_computer import this_computer_only, without_folders
from tessellate.core import (
    deps,
    diskspace,
    media_process,
    ocr,
)
from tessellate.core.database import MediaUpload
from tessellate.core.deps import get_session
from tessellate.entry import manager_purge
from tessellate.api.routes_files_ocr import (  # noqa: E402,F401
    _checked_engine,
    _forget_regions,
    _local_pdf_text,
    _page_read_key,
    _set_edited_reading,
)
from tessellate.api import routes_files as _base  # patched on the original by tests: read late
from tessellate.api.routes_files import (
    _within,
    safe_filename,
    MediaUploadOut,
    _existing_upload,
)

router = APIRouter(tags=["files"])


#: Where generated files land by default. Beside the notes rather than in the
#: OS Downloads folder, so "where your data is" stays one answer unless the
#: user deliberately points it elsewhere, see `_exports_dir` below, added
#: after a direct request for a configurable location ("I have to dig in the
#: app data files to find and access them").
EXPORTS_DIRNAME = "exports"


#: A generated export is text or a small archive, never a media library.
MAX_SAVE_BYTES = 50 * 1024 * 1024


def _exports_dir() -> Path:
    """`export_save_dir` preference if set (validated at save time, see
    `_validated_export_dir` in routes_settings.py: so this is always a real,
    writable directory when non-empty), else the default beside the notes.
    """
    custom = deps.get_config().get_preference("export_save_dir", "")
    return Path(custom) if custom else deps.get_config().data_dir / EXPORTS_DIRNAME


class SaveFileBody(BaseModel):
    """One file the browser built and wants written to disk."""

    filename: str = Field(min_length=1, max_length=120)
    #: Base64, because the same route has to carry a .zip as well as a .md.
    content_base64: str = Field(max_length=bounds.FILE_BASE64_MAX)


def export_target(filename: str) -> Path:
    """Where an export of this name goes: the exports folder (made if need be), never over a file already there."""
    exports = _exports_dir()
    exports.mkdir(parents=True, exist_ok=True)
    target = _within(exports, safe_filename(filename), typed=True)
    # Never silently overwrite: two exports of the same chat on the same day
    # are two files someone may want to compare.
    if target.exists():
        stem, suffix = target.stem, target.suffix
        stamp = clock.wall().strftime("%Y%m%d-%H%M%S")
        target = _within(exports, f"{stem}-{stamp}{suffix}", typed=True)
    return target


@router.post("/files/save", dependencies=[Depends(this_computer_only)])
def save_generated_file(body: SaveFileBody) -> dict:
    """Write a generated export next to the notes and say where it went."""
    try:
        data = base64.b64decode(body.content_base64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(status_code=422, detail="That file couldn't be read.") from exc
    if len(data) > MAX_SAVE_BYTES:
        raise HTTPException(status_code=413, detail="That file is too large to save.")

    target = export_target(body.filename)
    #: A half-written export is worse than no export: it lands in the folder
    #: Settings lists, under the name the person chose, and opens as a
    #: truncated file rather than as an obvious failure. `write_bytes`
    #: truncates first and fills after, so out of space leaves exactly that.
    with diskspace.partial_write(target):
        target.write_bytes(data)
    return {"path": str(target), "filename": target.name, "bytes": len(data)}


#: **What is in the exports folder, and each file back out of it.**
#:
#: Asked for directly (INBOX 159): "exported or downloaded files and images
#: etc should appear in the notifications to be accessible, maybe there should
#: also be an area somewhere maybe in settings to open the exports folder
#: location and access exported or downloaded files". `save_generated_file`
#: above wrote the files and `open_exports_folder` below reveals the folder,
#: but only on the desktop, and only if you remembered a toast. This is the
#: list Settings draws and the download link each row carries, so a browser
#: tab can get its exports back too: a file the app wrote is served from the
#: folder it wrote it to, contained by `_within` exactly as the write
#: was.
#:
#: Newest first and capped, because the folder grows one file per export for
#: as long as the app is used and a settings screen is not a file manager;
#: the folder itself is one click away for the rest.
EXPORTS_LIST_LIMIT = 50


@router.get("/files/exports")
def list_exports(
    request: Request,
    response: Response,
    limit: int = Query(EXPORTS_LIST_LIMIT, ge=1, le=500),
    offset: int = Query(0, ge=0),
    cursor: str | None = paging.cursor_param(),
) -> dict:
    """The exports folder, newest first, paged like every other growing list
    (`limit`/`offset`, `X-Total-Count` for the whole). Sorted on the raw mtime
    with the name as the tie-break: two files saved within one second, which
    CI's disks manage easily, would otherwise come back in either order."""
    offset = paging.start(cursor, offset)
    exports = _exports_dir()
    if not exports.is_dir():
        response.headers["X-Total-Count"] = "0"
        return {"path": without_folders(request, str(exports)), "files": []}
    rows = []
    for entry in exports.iterdir():
        if not entry.is_file() or entry.name.startswith("."):
            continue
        stat = entry.stat()
        rows.append(
            (
                stat.st_mtime,
                entry.name,
                {
                    "filename": entry.name,
                    "bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                },
            )
        )
    rows.sort(key=lambda row: (row[0], row[1]), reverse=True)
    response.headers["X-Total-Count"] = str(len(rows))
    paging.finish(response, offset, limit, len(rows))
    return {"path": without_folders(request, str(exports)), "files": [row[2] for row in rows[offset : offset + limit]]}


@router.get("/files/exports/{filename}")
def download_export(filename: str) -> FileResponse:
    """One exported file, as a download. `safe_filename` and `_within`
    are the same two locks the write went through, in the same order."""
    exports = _exports_dir()
    target = _within(exports, safe_filename(filename), typed=True)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="That export is no longer there.")
    return FileResponse(str(target), filename=target.name)


@router.post("/files/open-exports-folder", dependencies=[Depends(this_computer_only)])
def open_exports_folder() -> dict:
    """Reveal the exports folder in the OS file manager.

    Asked for directly ("I have to dig in the app data files to find and
    access them") after `save_generated_file` above started writing graph
    PNGs, chat exports and the like into `data_dir/exports` with only a
    toast naming the path, real, but no help finding it again later.
    Desktop only: a browser tab has no file manager to hand this to, and
    `webbrowser.open`-ing a `file://` URL from a server request a browser
    could also reach is a foothold a purely local desktop shell doesn't
    have to give a page.
    """
    if os.getenv("TESSELLATE_DESKTOP") != "1":
        raise HTTPException(
            status_code=409, detail="Only the desktop app can open a file manager window."
        )
    exports = _exports_dir()
    _base.reveal_folder(exports, "the exports folder")
    return {"path": str(exports)}


class MediaRenameBody(BaseModel):
    original_name: bounds.name_of(300)


@router.put("/media/{upload_id}", response_model=MediaUploadOut)
def rename_media(
    upload_id: int, body: MediaRenameBody, session: Session = Depends(get_session)
) -> MediaUploadOut:
    """Rename a Library image, the display name only.

    `original_name` is a label, exactly like `Attachment.filename`: the bytes
    live under `upload.filename`, a generated name, and nothing here touches
    the disk. So it goes through the same validator rather than a laxer one of
    its own: two "rename a file" endpoints in one module with two different
    ideas of what a filename may contain is how the strict one quietly stops
    being the rule.
    """
    upload = deps.get_or_404(session, MediaUpload, upload_id, "That upload could not be found.")
    try:
        upload.original_name = manager_purge.validate_attachment_filename(body.original_name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return MediaUploadOut(
        id=upload.id, url=f"/media/{upload.filename}", original_name=upload.original_name
    )


class CaptionBody(BaseModel):
    #: The write-once rule (`captioning.caption_and_store`) otherwise leaves
    #: an existing caption alone, this is the one way to overwrite one,
    #: asked for directly: "if one is already there, another doesn't need
    #: to be written unless the user presses the button to rewrite it."
    force: bool = False
    #: A caption typed by hand instead of generated, asked for directly
    #: ("allow for manual input of image captions"). `None` (the default)
    #: means "generate one"; any string, including "", sets the caption to
    #: exactly that text and skips the model entirely, a person editing a
    #: caption is not asking for a second opinion. `""` clears it back to
    #: uncaptioned rather than storing an empty string as if it meant
    #: something, matching the null/"not captioned yet" convention
    #: `MediaUpload.caption` already uses.
    text: str | None = Field(default=None, max_length=2000)
    #: Who wrote `text` (the owner, 2026-09-24). "hand" is a person at a caption field,
    #: which is every caller but one. "app" is the app describing a picture
    #: it made itself, a board export's "Part of the mind map ..., exported
    #: from Tessellate" line: stored as written by `APP_CAPTION_AUTHOR` and not
    #: as edited, so the lightbox and the Library card stop saying "typed by
    #: hand" about text nobody typed, and a vision model that later replaces
    #: it is credited alone rather than read as a person's edit. Kept in
    #: `caption_model` rather than a new column: that field already means
    #: "who wrote this caption", and a sentinel there needs no migration.
    source: Literal["hand", "app"] = "hand"


#: The name the app's own captions are credited to (see `CaptionBody.source`).
#: A stored sentinel, not copy: captions written before the rename to
#: Tessellate carry it, so it stays; the lightbox shows the current name.
APP_CAPTION_AUTHOR = "MemoryMap"  # brand: keep


@router.post("/media/{upload_id}/library", response_model=MediaUploadOut)
def save_media_to_library(upload_id: int, session: Session = Depends(get_session)) -> MediaUploadOut:
    """Save a board-only picture to the Library: it is listed from now on and
    its readers (text, caption) start, as for a direct upload (K18)."""
    upload = _existing_upload(session, upload_id)
    if upload.board_only:
        upload.board_only = False
        session.commit()
        session.refresh(upload)
        media_process.process_committed_upload(upload, deps.get_config().data_dir / "media")
    return MediaUploadOut(
        id=upload.id,
        url=f"/media/{upload.filename}",
        original_name=upload.original_name,
        ocr_text=upload.ocr_text or "",
        caption=upload.caption or "",
        caption_model=upload.caption_model or "",
        caption_edited=upload.caption_edited,
        created_at=upload.created_at.isoformat() if upload.created_at else "",
        board_only=False,
    )


@router.delete("/media/{upload_id}/library", status_code=204)
def unsave_media_from_library(upload_id: int, session: Session = Depends(get_session)) -> None:
    """The Undo of Add to library: the picture is private to its chat again
    and drops out of the Library and search (L-chat-680)."""
    upload = _existing_upload(session, upload_id)
    upload.board_only = True
    session.commit()


def _set_caption_by_hand(session: Session, upload, body: CaptionBody) -> None:  # noqa: ANN001
    # A hand-typed caption needs no model at all, set it and return,
    # skipping every Ollama/vision-model check.
    stripped = body.text.strip() or None
    upload.caption = stripped
    if stripped and body.source == "app":
        upload.caption_model = APP_CAPTION_AUTHOR
        upload.caption_edited = False
    elif stripped:
        # `caption_model` is left as-is: if this text started as one
        # model's caption, the badge can still credit it alongside
        # "edited" instead of losing that history the moment someone
        # fixes a typo (see MediaUpload.caption_edited's docstring).
        upload.caption_edited = True
    else:
        # Cleared back to "no caption", a full reset, not a caption
        # with nothing to show for whichever model or person last wrote one.
        upload.caption_model = None
        upload.caption_edited = False
    session.commit()


def _describe_media_document(session: Session, upload) -> None:  # noqa: ANN001
    """The same document describer the attachment route uses, for the
    rows that arrived through `/media/upload` rather than as a note's
    attachment: both kinds land in the same Files sub-tab, and a
    button that works on one of them and 415s on the other would be
    the same report again from the other side."""
    if not deps.get_ollama().is_running():
        raise HTTPException(status_code=409, detail="The AI model isn't running.")
    media_dir = deps.get_config().data_dir / "media"
    path = _within(media_dir, upload.filename)
    readable = (upload.ocr_text or "").strip() or _base._extracted_text(path)
    if not readable:
        raise HTTPException(status_code=415, detail="There is no readable text in this file to describe.")
    models = deps.get_model_manager()
    described = captioning.describe_document(readable, models, deps.get_ollama())
    upload.caption = described or None
    upload.caption_model = models.utility_model() if described else None
    upload.caption_edited = False
    session.commit()


def _caption_picture(session: Session, upload, force: bool) -> None:  # noqa: ANN001
    if not deps.get_ollama().is_running():
        raise HTTPException(status_code=409, detail="The AI model isn't running.")
    if not deps.get_model_manager().resolve_vision_model(deps.get_ollama()):
        raise HTTPException(
            status_code=409,
            detail="No installed model can read images. Install or pick one in Settings, Models.",
        )
    media_dir = deps.get_config().data_dir / "media"
    with unsealed(media_dir / upload.filename) as plain:
        captioning.caption_and_store(upload.id, plain, force=force)
    session.refresh(upload)


@router.post("/media/{upload_id}/caption", response_model=MediaUploadOut)
def caption_media(
    upload_id: int, body: CaptionBody = CaptionBody(), session: Session = Depends(get_session)
) -> MediaUploadOut:
    """Generate (or, with `force`, regenerate) a caption for one image, or, 
    with `text`, set one by hand. The manual-generate trigger and the
    manual-edit field are both reached from the Library and the Notes tab.

    Runs synchronously: captioning one image is a single model round trip,
    no different in shape from the AI-edit or link-reason calls this app
    already blocks on behind a spinner. `caption_and_store` opens its own
    session (the same shape `ocr.extract_and_store` uses from a background
    thread): `session.refresh` below picks up what it committed.
    """
    upload = _existing_upload(session, upload_id)
    is_picture = Path(upload.filename).suffix.lower() in captioning.CAPTION_SUFFIXES
    if body.text is not None:
        _set_caption_by_hand(session, upload, body)
    elif not is_picture:
        if not (upload.caption and not body.force):
            _describe_media_document(session, upload)
    else:
        _caption_picture(session, upload, body.force)
    return MediaUploadOut(
        id=upload.id,
        url=f"/media/{upload.filename}",
        original_name=upload.original_name,
        ocr_text=upload.ocr_text or "",
        caption=upload.caption or "",
        caption_model=upload.caption_model or "",
        caption_edited=upload.caption_edited,
        vision_ocr_text=upload.vision_ocr_text or "",
        vision_ocr_model=upload.vision_ocr_model or "",
    )


class OcrBody(BaseModel):
    #: A correction typed by hand instead of re-run, asked for directly
    #: ("allow the user to access, view, and edit OCR extracted text"),
    #: same "None means generate, any string sets it exactly" convention as
    #: `CaptionBody.text`. `""` clears it back to "nothing extracted",
    #: matching `ocr_text`'s own null/"not run or found nothing" meaning.
    text: str | None = Field(default=None, max_length=10_000)
    #: True only from the workspace's editor: the text is a correction the
    #: person made to the sections on screen, so those sections must stay what
    #: is shown (`_set_edited_reading`). Any other text-setting call (a
    #: fixture, a clear, an import) just replaces the stored text and lets the
    #: sections be derived again.
    edited: bool = False
    #: The local engine to read with (INBOX 717): "" for the automatic pick,
    #: or "tesseract" / "rapidocr" by name, validated like a reader.
    engine: str = Field(default="", max_length=20)


def _read_again(session: Session, upload: MediaUpload, engine: str, is_pdf: bool) -> None:
    #: A missing engine used to come back as a 200 with no text, which the
    #: workspace painted as "Read <file>." over an empty panel. Say so.
    choice = _checked_engine(engine)
    reason = "" if is_pdf else ocr.unavailable_reason(choice)
    if reason:
        raise HTTPException(status_code=409, detail=reason)
    media_dir = deps.get_config().data_dir / "media"
    #: **A person pressing Read again is the one case that must read.**
    #: This called `extract_and_store`, whose guards ("once per picture",
    #: "stand down when a vision model exists") are right for the
    #: background pass after an upload and wrong here: with a reading on
    #: the row, or a model running, "Read again" did nothing at all.
    read = _local_pdf_text if is_pdf else _base._local_text
    with unsealed(media_dir / upload.filename) as plain:
        text = read(plain, choice)
    if text is None:
        raise HTTPException(status_code=409, detail=ocr.failed_read_reason(choice))
    #: No words marks an unread picture as read, and never wipes a reading that has some.
    if text or upload.ocr_text is None:
        upload.ocr_text = text
        session.commit()
        _forget_regions(_page_read_key(None, upload.id))
    session.refresh(upload)


@router.post("/media/{upload_id}/ocr", response_model=MediaUploadOut)
def ocr_media(
    upload_id: int, body: OcrBody = OcrBody(), session: Session = Depends(get_session)
) -> MediaUploadOut:
    """Re-read one image with Tesseract, or, with `text`, set the
    extracted text by hand. The manual retry asked for directly: `ocr_text`
    otherwise only ever gets written once, automatically, at the moment the
    image is actually saved into a note/document/chat (`core/media_process.
    py`), this is the only way to try again (a first Tesseract pass that
    misread something, or ran before Tesseract was installed) or to correct
    what it found.

    `extract_text`/`extract_and_store` (core/ocr.py) have no write-once
    guard of their own, every call re-reads the image, which is exactly
    what "retry" needs, no `force` field required. Runs synchronously:
    local OCR is fast, and the frontend already blocks caption/vision-OCR
    regenerate behind a spinner the same way.
    """
    upload = _existing_upload(session, upload_id)
    suffix = Path(upload.filename).suffix.lower()
    is_pdf = suffix == ".pdf"
    if not is_pdf and suffix not in ocr.OCR_SUFFIXES:
        raise HTTPException(status_code=415, detail="Only images and PDFs can be read this way.")
    if body.text is not None:
        upload.ocr_text = body.text.strip() or None
        ocr.text_set_by_hand(upload.id)
        session.commit()
        if body.edited:
            _set_edited_reading(_page_read_key(None, upload.id), upload.ocr_text, "tesseract")
        else:
            _forget_regions(_page_read_key(None, upload.id))
    else:
        _read_again(session, upload, body.engine, is_pdf)
    return MediaUploadOut(
        id=upload.id,
        url=f"/media/{upload.filename}",
        original_name=upload.original_name,
        ocr_text=upload.ocr_text or "",
        caption=upload.caption or "",
        caption_model=upload.caption_model or "",
        caption_edited=upload.caption_edited,
        vision_ocr_text=upload.vision_ocr_text or "",
        vision_ocr_model=upload.vision_ocr_model or "",
    )
