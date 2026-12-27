"""The line a note, a document or an answer opens on: what names it when it has no title. Pure, and safe on None."""

from __future__ import annotations


def of(text: object) -> str:
    """The first line with anything on it, trimmed; "" for none."""
    return str(text or "").strip().split("\n", 1)[0].strip()


def unmarked(text: object) -> str:
    """`of`, without the `#` marks that make it a heading."""
    return of(text).lstrip("# ")


def question_title(question: object) -> str:
    """A question as a chat's name: one line, a stray trailing backslash (a
    pasted escape, "what is there about a gaming mouse?\\") dropped, cut at 60."""
    text = " ".join(str(question or "").split()).rstrip("\\ ")
    return text if len(text) <= 60 else text[:59].rstrip() + "…"
