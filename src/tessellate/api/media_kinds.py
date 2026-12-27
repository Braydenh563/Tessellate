"""What `/media/upload` stores a file as, and how a kept one is served (out of routes_files.py, size cap)."""

from __future__ import annotations

import re

from fastapi import HTTPException

from tessellate.api.downloads import attachment_headers

#: Pictures no browser draws: refused with their own words rather than kept as a file nobody can see.
UNSHOWN_PICTURES = frozenset({".heic", ".heif", ".tif", ".tiff", ".jfif", ".apng"})
#: A kept file's ending, as it goes on the disk and the address; anything odder is stored as ".bin".
_PLAIN_SUFFIX = re.compile(r"\.[a-z0-9_-]{1,11}")


def stored_suffix(suffix: str, direct: bool, shown: frozenset[str]) -> tuple[str, bool]:
    """The ending to store under, and whether this is a plain file (L-general-4610): the Library's own
    Upload (`direct`) keeps any file, as it is; a picture put in a note keeps only what can be shown."""
    if suffix in shown:
        return suffix, False
    if suffix in UNSHOWN_PICTURES:
        raise HTTPException(415, f"{suffix[1:].upper()} pictures cannot be shown here. Save it as a JPEG or PNG and add that.")
    if not direct:
        raise HTTPException(415, "Only images, PDFs and MP4 or WebM video can be put in a note this way. Use the note's attachments for anything else.")
    return (suffix if _PLAIN_SUFFIX.fullmatch(suffix) else ".bin"), True


def download(name: str) -> dict:
    """A plain file is only ever a download: never typed by its name, never run in the page."""
    headers = {**attachment_headers(name), "Content-Security-Policy": "sandbox; default-src 'none'"}
    return {"media_type": "application/octet-stream", "headers": headers}
