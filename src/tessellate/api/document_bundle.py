"""A document's "with pictures" zip read back in (roam 1226): the other half of `docexport.bundle`.

One Markdown file at the top and the pictures in `assets/`; the pictures go back into the notebook
and the links point at them again, so what comes in is what went out."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from tessellate.core import first_line, zipread
from tessellate.core.docexport import ASSET_DIR
from tessellate.core.picture_kinds import MEDIA

#: The most pictures one document brings; a zip of thousands is an archive, not a document.
MAX_PICTURES = 200
NOT_ONE = "A zip here is a document with its pictures: one Markdown file at the top, pictures in assets."


def read(data: bytes, name: str, session: Session, cap: int) -> tuple[str, str]:
    """(title, markdown) of the document in the zip, its pictures stored; 422 for any other zip."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = [info for info in archive.infolist() if not info.is_dir()]
            text = zipread.member_bytes(archive, _markdown(files), cap).decode("utf-8-sig")
            text = _with_pictures(session, archive, files, text, cap)
    except (*zipread.UNREADABLE, zipread.MemberTooLarge, zipread.MemberUnreadable) as exc:
        raise HTTPException(status_code=422, detail=NOT_ONE) from exc
    return _titled(text, Path(name).stem)


def _markdown(files: list[zipfile.ZipInfo]) -> zipfile.ZipInfo:
    top = [info for info in files if "/" not in info.filename]
    if len(top) != 1 or not top[0].filename.lower().endswith(".md") or any(
        not info.filename.startswith(f"{ASSET_DIR}/") for info in files if info is not top[0]
    ):
        raise HTTPException(status_code=422, detail=NOT_ONE)
    return top[0]


def _with_pictures(session: Session, archive: zipfile.ZipFile, files: list, text: str, cap: int) -> str:
    """`text` with each linked `assets/` picture stored and its link pointed at it. One that is not a
    picture stays as written."""
    linked = [info for info in files if f"]({info.filename})" in text and Path(info.filename).suffix.lower() in MEDIA]
    for info in linked[:MAX_PICTURES]:
        stored = _store(session, Path(info.filename).name, zipread.member_bytes(archive, info, cap))
        if stored:
            text = re.sub(re.escape(f"]({info.filename})"), lambda _: f"]({stored})", text)
    return text


def _store(session: Session, name: str, data: bytes) -> str | None:
    """The picture's new address, through the same door (and checks) as one pasted into a document."""
    from tessellate.api.routes_files import upload_media

    try:
        made = upload_media(
            UploadFile(io.BytesIO(data), filename=name), direct=False, board=False, pasted=True,
            trust_svg=False, private=False, session=session,
        )
    except HTTPException as exc:
        if exc.status_code == 409:  # locked: nothing may land, so say so rather than lose them all
            raise
        return None
    return made["url"]


def _titled(text: str, fallback: str) -> tuple[str, str]:
    """The export writes the title as a heading above the text; it goes back to being the title."""
    opening = first_line.of(text)
    heading = opening[2:].strip() if opening.startswith("# ") else ""
    if not heading:
        return fallback[:200] or "Imported", text
    return heading[:200], text.lstrip().removeprefix(opening.strip()).lstrip("\n")
