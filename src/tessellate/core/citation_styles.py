"""Reading an added .csl file: what a whole style is, and the name a document calls it by.

The file is untrusted. It goes through the one XML door (`safe_xml`: no DTD, no entity, nothing fetched),
is never shown as markup, and the page's processor is the only thing that runs it.
"""

from __future__ import annotations

import re
import unicodedata

from fastapi import HTTPException

from tessellate.core.citations import STYLES
from tessellate.core.limits import STYLE_FILE_MB
from tessellate.core.safe_xml import parse_xml_document

MAX_BYTES = STYLE_FILE_MB * 1024 * 1024
SLUG_MAX = 40
_NS = "{http://purl.org/net/xbiblio/csl}"


def _refuse(sentence: str) -> HTTPException:
    return HTTPException(status_code=422, detail=sentence)


def read(text: str) -> tuple[str, bool]:
    """`(title, is it a footnote style)` of a whole style; a 422 with a plain sentence otherwise."""
    if len(text.encode("utf-8", "replace")) > MAX_BYTES:
        raise _refuse(f"That file is larger than {STYLE_FILE_MB} MB. A citation style is far smaller.")
    nothing = "There is no style in that file. A citation style is a .csl file."
    if not text.strip():
        raise _refuse(nothing)
    root = parse_xml_document(text.lstrip("\ufeff"), "CSL style")
    info = root.find(f"{_NS}info")
    title = " ".join((info.findtext(f"{_NS}title") or "").split()) if info is not None else ""
    if root.tag != f"{_NS}style" or not title:
        raise _refuse(nothing)
    for link in info.findall(f"{_NS}link"):
        if link.get("rel") == "independent-parent":
            parent = (link.get("href") or "").rstrip("/").rsplit("/", 1)[-1][:80]
            raise _refuse(f"That style only points to another one, “{parent}”. Add the file of “{parent}” instead.")
    if root.find(f"{_NS}citation/{_NS}layout") is None:
        raise _refuse(nothing)
    return title[:200], root.get("class") == "note"


def slug(title: str, taken: set[str]) -> str:
    """The name a document writes after `citations:`: a-z, 0-9 and hyphens, never a built-in style's."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:SLUG_MAX].rstrip("-") or "style"
    found, number = base, 1
    while found in STYLES or found in taken:
        number += 1
        tail = f"-{number}"
        found = base[: SLUG_MAX - len(tail)].rstrip("-") + tail
    return found
