"""A document's "with pictures" zip read back in (roam 1226): the other half of `docexport.bundle`.

One Markdown file at the top and the pictures in `assets/`; the pictures go back into the notebook
and the links point at them again, so what comes in is what went out. All of it or nothing."""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from tessellate.api import bounds
from tessellate.core import deps, first_line, zipread
from tessellate.core.database import MediaUpload
from tessellate.core.docexport import ASSET_DIR, BUNDLE_SOURCE, bundle_markdown, heading_of
from tessellate.core.picture_kinds import MEDIA
from tessellate.repo import uploads as uploads_repo

#: The most pictures one document brings; a zip of thousands is an archive, not a document.
MAX_PICTURES = 200
NOT_ONE = "A zip here is a document with its pictures: one Markdown file at the top, pictures in assets."
TOO_MANY = f"That zip holds more than {MAX_PICTURES} pictures."
TOO_HEAVY = f"The pictures in that zip are larger than {bounds.FILE_TEXT_MAX // (1024 * 1024)} MB together."

def _picture_sizes(infos: list[zipfile.ZipInfo]) -> list[int]:
    return [info.file_size for info in infos if Path(info.filename).suffix.lower() in MEDIA]


def too_big_to_import(data: bytes, cap: int) -> str | None:
    """Said by the export that makes a zip `opened` would turn away: the same numbers, from the same names."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        pictures = _picture_sizes(archive.infolist())
    if len(pictures) <= MAX_PICTURES and max(sum(pictures), len(data)) <= cap:
        return None
    return f"This zip can't be imported back here: that takes up to {MAX_PICTURES} pictures and {cap // (1024 * 1024)} MB."


#: A link into `assets/`, its caption kept. Bounded, so a text of openers is read once.
_ASSET_LINK = re.compile(
    rf"\]\({ASSET_DIR}/((?:[^()\n\"]|\([^()\n\"]{{0,200}}\)){{1,300}}?)"
    r"""((?:[ \t]+(?:"[^"\n]{0,500}"|'[^'\n]{0,500}'))?\))"""
)


@contextmanager
def opened(
    data: bytes, name: str, session: Session, cap: int, check: Callable[[str, str], None]
) -> Iterator[tuple[str, str]]:
    """(title, markdown) of the document in the zip, its pictures stored; 422 for any other zip.

    `cap` bounds the Markdown, and the pictures' bytes together. `check` refuses a title or text a
    save would refuse. A failure here or in the caller's block takes the stored pictures back."""
    title, text, pictures = _read(data, name, cap)
    check(title, text)
    made: dict[str, dict] = {}
    try:
        for path, blob in pictures.items():
            stored = _store(session, Path(path).name, blob)
            if stored:
                made[path] = stored

        def point(found: re.Match[str]) -> str:
            stored = made.get(f"{ASSET_DIR}/{found[1]}")
            return f"]({stored['url']}{found[2]}" if stored else found[0]

        text = _ASSET_LINK.sub(point, text)
        check(title, text)  # the new addresses are longer than the old
        yield title, text
    except BaseException:
        _discard(session, [stored["id"] for stored in made.values()])
        raise


def _read(data: bytes, name: str, cap: int) -> tuple[str, str, dict[str, bytes]]:
    """(title, markdown, {path: bytes} of the pictures it links), all read and checked before any is stored."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            files = {info.filename: info for info in entries if not (info.is_dir() or _litter(info.filename))}
            if len(_picture_sizes(list(files.values()))) > MAX_PICTURES:
                raise HTTPException(status_code=422, detail=TOO_MANY)
            files = _unwrapped(files)
            document = _markdown(files)
            text = zipread.member_bytes(archive, document, cap).decode("utf-8-sig")
            title, text = _as_written(archive, files, text, Path(name).stem, cap)
            linked = dict.fromkeys(f"{ASSET_DIR}/{found[1]}" for found in _ASSET_LINK.finditer(text))
            pictures, left = {}, cap
            for path in linked:
                if path in files and Path(path).suffix.lower() in MEDIA:
                    try:
                        pictures[path] = zipread.member_bytes(archive, files[path], left)
                    except zipread.MemberTooLarge as exc:
                        raise HTTPException(status_code=413, detail=TOO_HEAVY) from exc
                    left -= len(pictures[path])
    except (*zipread.UNREADABLE, zipread.MemberTooLarge, zipread.MemberUnreadable) as exc:
        raise HTTPException(status_code=422, detail=NOT_ONE) from exc
    return title, text, pictures


def _litter(path: str) -> bool:
    """What a Mac or Windows adds when it zips a folder: never part of the document."""
    name = path.rsplit("/", 1)[-1].lower()
    return path.startswith("__MACOSX/") or name.startswith("._") or name in (".ds_store", "thumbs.db", "desktop.ini")


def _unwrapped(files: dict[str, zipfile.ZipInfo]) -> dict[str, zipfile.ZipInfo]:
    """A folder zipped whole (unzip, then compress the folder) is read as what is in it."""
    tops = {path.split("/", 1)[0] for path in files}
    if len(tops) != 1 or tops == {ASSET_DIR} or not all("/" in path for path in files):
        return files
    return {path.split("/", 1)[1]: info for path, info in files.items()}


def _markdown(files: dict[str, zipfile.ZipInfo]) -> zipfile.ZipInfo:
    top = [path for path in files if "/" not in path]
    if len(top) != 1 or not top[0].lower().endswith(".md") or any(
        not path.startswith(f"{ASSET_DIR}/") for path in files if path != top[0]
    ):
        raise HTTPException(status_code=422, detail=NOT_ONE)
    return files[top[0]]


def _lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def _as_written(archive: zipfile.ZipFile, files: dict, text: str, fallback: str, cap: int) -> tuple[str, str]:
    """(title, text) as the document was. The visible Markdown decides: the hidden source is read only where it still
    says the same, and what the export added (the zip's comment, lost by a re-zip) comes off only while it is as written."""
    try:
        said = json.loads(archive.comment)
        title, added, sha = str(said["title"])[:200], int(said["added"]), said["sha"]
    except (ValueError, TypeError, KeyError):
        title, added, sha = "", 0, None  # no comment, or not ours
    plain = _lf(text)
    read = _titled(plain, fallback)
    if BUNDLE_SOURCE in files:
        source = zipread.member_bytes(archive, files[BUNDLE_SOURCE], cap).decode("utf-8")
        for name in [title] if title else [read[0], heading_of(plain)]:
            if name and _lf(bundle_markdown(source, name)) == plain:
                return name, source if plain == text else _lf(source)
    if 0 <= added <= len(plain) and sha in {hashlib.sha256(one.encode("utf-8")).hexdigest() for one in (text, plain)}:
        return title, plain[added:]
    return read


def _store(session: Session, name: str, data: bytes) -> dict | None:
    """The stored picture, through the same door (and checks) as one pasted into a document;
    None for one that door turns away."""
    from tessellate.api.routes_files import upload_media

    try:
        return upload_media(
            UploadFile(io.BytesIO(data), filename=name), direct=False, board=False, pasted=True,
            trust_svg=False, private=False, session=session,
        )
    except HTTPException as exc:
        if exc.status_code not in (413, 415, 422):  # locked, say: nothing may land, so say so
            raise
        return None


def _discard(session: Session, upload_ids: list[int]) -> None:
    """Take back pictures nothing came to name."""
    session.rollback()
    for upload_id in upload_ids:
        upload = session.get(MediaUpload, upload_id)
        if upload is not None:
            (deps.get_config().data_dir / "media" / upload.filename).unlink(missing_ok=True)
            uploads_repo.delete_upload(session, upload)
    session.commit()


def _titled(text: str, fallback: str) -> tuple[str, str]:
    """A hand-made zip's opening heading is its title; else the file's name is."""
    opening = first_line.of(text)
    heading = opening[2:].strip() if opening.startswith("# ") else ""
    if not heading:
        return fallback[:200] or "Imported", text
    return heading[:200], text.lstrip().removeprefix(opening.strip()).lstrip("\n")
