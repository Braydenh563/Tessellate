"""The line a note, a document or an answer opens on: what names it when it has no title. Pure, and safe on None."""

from __future__ import annotations


def of(text: object) -> str:
    """The first line with anything on it, trimmed; "" for none."""
    return str(text or "").strip().split("\n", 1)[0].strip()


def unmarked(text: object) -> str:
    """`of`, without the `#` marks that make it a heading."""
    return of(text).lstrip("# ")
