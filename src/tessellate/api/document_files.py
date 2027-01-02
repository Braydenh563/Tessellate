"""File names and types on the way into and out of a document (L-documents-208, 212, 225).

Split from `routes_documents.py` (a file-size cap): which suffix an upload is read as, what its
title and type become, and the name an export is saved under.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from tessellate.api import bounds
from tessellate.core.safe_filename import safe_filename
from tessellate.core import deps, diskspace, docview, file_drop, filetypes, picture_kinds, sealed_files
from tessellate.entry import private_files
from tessellate.repo import uploads as uploads_repo

_TEXT_SUFFIXES = docview.PLAIN_TEXT_SUFFIXES | docview.MARKDOWN_SUFFIXES | docview.CODE_SUFFIXES


def _looks_like_text(head: bytes) -> bool:
    """No NUL and almost no other control bytes in the first block: text, in any encoding that reads as UTF-8."""
    if b"\0" in head:
        return False
    controls = sum(1 for b in head if b < 9 or 13 < b < 32 and b != 27)
    return controls * 50 <= len(head)


def import_suffix(file: UploadFile, suffix: str) -> str:
    """The suffix the upload is read as. A file the app has no reader for (`.kts`, `.ipynb`, `LICENSE`)
    is plain text when its first block reads as text; a text or code file with binary bytes in it is
    refused, so a card never shows control characters."""
    if suffix in docview.VIEWABLE_SUFFIXES and suffix not in _TEXT_SUFFIXES:
        return suffix
    head = file.file.read(8192)
    file.file.seek(0)
    if _looks_like_text(head):
        return suffix if suffix in docview.VIEWABLE_SUFFIXES else ".txt"
    what = "a binary file" if suffix in _TEXT_SUFFIXES else f"a {suffix or 'file'}"
    raise HTTPException(
        status_code=415,
        detail=f"Can't read {what}. This takes documents, spreadsheets, PDFs, and anything that is text.",
    )


def import_title(name: str, suffix: str, viewed: docview.ViewedFile) -> str:
    """The file's name without its extension, except a code file whose extension is a spelling of its
    type (`a.tsx`, `s.sh`): the title keeps it, so export gives the same file name back."""
    stem = Path(name).stem
    bare = suffix.lstrip(".")
    if suffix not in docview.VIEWABLE_SUFFIXES and Path(name).suffix:
        return Path(name).name[:200]
    if viewed.source != "converted" and bare in filetypes.ALIASES and filetypes.is_code(filetypes.normalise(bare)):
        stem = Path(name).name
    return stem[:200] or "Imported"


def named_type(name: str, title: str, file_type: str) -> str:
    """The type of a file known by its name as well as its words: source, and a plain file whose title is its whole
    name (`LICENSE`). Empty for prose, which is the same under any name (`plan (1).txt`)."""
    return file_type if title == name[:200] or (filetypes.is_code(file_type) and file_type != "txt") else ""


def import_type(suffix: str) -> str:
    """A text file's type; a code suffix with no type of its own (`.mk`) is plain text, not markdown."""
    bare = suffix.lstrip(".")
    #: A source extension the app has no reader for but does have a type for (`.lua`, `.ps1`, `Makefile`) opens as that code type (L-documents-290).
    known = filetypes._resolve(bare)
    if suffix not in docview.VIEWABLE_SUFFIXES:
        return known if known and filetypes.is_code(known) else "txt"
    if suffix in docview.CODE_SUFFIXES and known is None:
        return "txt"
    return filetypes.normalise(bare)




def export_name(title: str, ext: str) -> str:
    """The saved file's name: the title's own extension when it names this type (`a.tsx`), none for
    `Makefile` and `Dockerfile`, which are their own names."""
    if ext in ("txt", "makefile", "dockerfile") and title.strip().lower() in docview.EXTENSIONLESS_CODE_NAMES:
        return safe_filename(title, "", "document")
    #: A bare dotfile (`.env`, `.gitignore`) is its own file name: the leading dot is the name's, not a hidden-file trick, and a plain-text export keeps it.
    bare = title.strip()
    if ext == "txt" and re.fullmatch(r"\.[A-Za-z0-9][A-Za-z0-9_-]{0,58}", bare):
        return bare
    return safe_filename(title, ext, "document", same=filetypes.spellings(ext))


def reviewed_pictures(staged: Path) -> tuple[str, list[tuple[str, bytes]]]:
    """The words and pictures of a Word file with tracked changes, which our own reader converts and
    leaves picture-free for a view; none for any other file."""
    if staged.suffix != ".docx" or not docview.docx_has_revisions(staged):
        return "", []
    return docview.docx_with_pictures(staged)


def with_pictures(session: Session, viewed: docview.ViewedFile, words: str, pictures: list[tuple[str, bytes]]) -> docview.ViewedFile:
    """`viewed` with `words` as its text, their pictures stored; `viewed` itself when there are none."""
    if not pictures:
        return viewed
    text, cut = docview._clip(_stored(session, words, pictures))  # noqa: SLF001
    return docview.ViewedFile(text=text, kind=viewed.kind, source=viewed.source, truncated=cut, encoding=viewed.encoding)


def _stored(session: Session, words: str, pictures: list[tuple[str, bytes]]) -> str:
    """A Word file's pictures stored as a pasted upload is (same types, opening bytes and sealing), and
    their markers in `words` turned into addresses. Nothing is committed: the caller's commit keeps them.
    One that cannot be shown (EMF, WMF, an SVG nothing has cleaned) leaves its words."""
    media_dir = deps.get_config().data_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    sealed = private_files.lands_sealed(session, False)
    if sealed is None:
        raise HTTPException(status_code=409, detail="Unlock first.")

    def stored(found: re.Match) -> str:
        at = int(found.group(2)) - 1
        if at not in urls:
            suffix, data = pictures[at]
            urls[at] = ""
            if suffix in picture_kinds.MEDIA and suffix != ".svg":
                try:
                    bounds.check_image_upload(data[:64], len(data), suffix)
                except HTTPException:
                    return found.group(1)
                name = f"{uuid.uuid4().hex}{suffix}"
                with diskspace.partial_write(media_dir / name):
                    file_drop.unless_committed(session, media_dir / name)
                    try:
                        sealed_files.append(media_dir / name, data, sealed=sealed)
                    except sealed_files.LooksSealed:
                        return found.group(1)
                    upload = uploads_repo.create_upload(session, name, f"word-picture{suffix}", len(data), False)
                    private_files.landed(session, upload, False)
                urls[at] = f"/media/{name}"
        return f"![{found.group(1)}]({urls[at]})" if urls[at] else found.group(1)

    urls: dict[int, str] = {}
    return re.sub("!\\[([^\\]\n]*)\\]\\(\x00(\\d+)\x00\\)", stored, words)
