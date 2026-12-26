"""A file name made from a title a person typed.
"""

from __future__ import annotations
import re


def safe_filename(
    title: str, extension: str, fallback: str = "note", limit: int = 60, same: frozenset[str] = frozenset()
) -> str:
    """A title is user text; it must not steer where the file lands."""
    #: A dot stays inside the name ("greet.py" is a code document's title), but never leads or trails it,
    #: so no title is "." or ".." or hides a file; a title that already ends in the extension is not given it twice.
    cleaned = re.sub(r"[^\w\s.-]", "", title or "").strip(" .") or fallback
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    #: `same`: other spellings of the type (`tsx` for `ts`): a title that ends in one keeps it, so `a.tsx` is not `a.tsx.ts`.
    if extension and any(cleaned.lower().endswith(f".{e.lower()}") and len(cleaned) > len(e) + 1 for e in {extension, *same}):
        return cleaned[:limit].strip(" .-") or fallback
    cleaned = cleaned[:limit].strip(" .-") or fallback
    return f"{cleaned}.{extension}" if extension else cleaned
