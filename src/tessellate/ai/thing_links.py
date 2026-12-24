"""A thing the notebook holds, said as a link the app opens (router.js `ROUTE_OBJECTS`)."""
from __future__ import annotations


def link(kind: str, ident: int, title: str) -> str:
    #: Every kind a chat answer names has an address the peek and the router read (lane P, router.js `ROUTE_OBJECTS`).
    path = {"note": "notes", "document": "docs", "diagram": "docs", "board": "library/board", "map": "library/board",
            "image": "library/image", "file": "library/file", "recording": "library/recording"}.get(kind)
    #: A title-less note's quoted words are not bold, as in the day lists (R9-15).
    mark = "" if title.startswith("“") else "**"
    return f"[{mark}{title}{mark}](#/{path}/{ident})" if path else f"**{title}**"


#: Addresses the peek's writer (`link`) has no line for (router.js `ROUTE_OBJECTS`).
_ADDRESS = {"reminder": "reminders", "goal": "notes/goals", "bookmark": "library/links", "contact": "library/contacts", "chat": "chat"}


def thing_address(kind: str, source: str) -> str:
    """A picture on a note is said as an image but addressed as the attachment it is (`#/library/file/N`)."""
    return "file" if kind == "image" and source not in ("media", "media_images") else kind


def thing_link(kind: str, ident: int, title: str) -> str:
    title = " ".join(str(title).replace("[", "(").replace("]", ")").split())
    path = _ADDRESS.get(kind)
    return f"[{title}](#/{path}/{ident})" if path else link(kind, ident, title)
