"""Making things that start in a place of their own, not on an act card (L-chat-1112).

Each is a `navigate` act: the page opens where the thing is made, and the person's
own press there is the consent. Today's note opens (or starts) on the timeline, a
document asks for its title in the page's own dialog, a board with no name opens
the template gallery, a link to clip asks before the page is fetched, and
dictation is the chat box's microphone. (/undo is "undo that", `composer_cancel.undo_reply`.)
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?:please\s+)?(?:can you\s+|could you\s+)?"
_TODAY = lazy_compile(
    _LEAD + r"(?:open|show(?: me)?|go to|take me to|start|write in)\s+"
    r"(?:(?:today['’]?s|todays)(?:\s+(?:note|page|journal|journal entry|daily note|diary))?"
    r"|(?:my|the|today['’]?s)\s+(?:journal|diary|daily note|daily page))$", re.I)
_DICTATE = lazy_compile(_LEAD + r"(?:start\s+)?(?:dictation|dictating|dictate)(?:\s+(?:a note|into the chat))?$", re.I)
_CLIP = lazy_compile(_LEAD + r"clip\s+(?:the page\s+|this page\s+|this\s+)?(?P<url>https?://\S+)$", re.I)
_DOCUMENT = lazy_compile(
    _LEAD + r"(?:start|create|make|open)\s+(?:me\s+)?(?:a |an )?(?:new |blank |empty )?(?:document|doc)"
    r"(?:\s+(?:called|named|titled)\s+(?P<t>[^:]+?))?$", re.I)
_BOARD = lazy_compile(_LEAD + r"(?:start|create|make|build|set up)\s+(?:me\s+)?(?:a |an )?(?:new |blank |empty )?(?:(?:white)?board|mind ?map)$", re.I)

#: What each place says as it opens.
LINES = {
    "todays-note": "Opening today's note. A day with none starts one.",
    "dictate": "Listening. Speak, then press the microphone again to stop.",
    "clip": "Clip this page as a note? The page is read only once you say so.",
    "doc-new": "A new document: say its title in the box.",
    "board-create": "A new board: pick a start (blank, a mind map or a template).",
}


def read(text: str) -> dict | None:
    """The place `text` asks for, as a navigate act, or None."""
    said = " ".join(text.split()).rstrip(" .!")
    if found := _CLIP.match(said):
        return {"intent": "navigate", "surface": "clip", "url": found.group("url")}
    if found := _DOCUMENT.match(said):
        title = (found.group("t") or "").strip()
        return {"intent": "navigate", "surface": "doc-new", **({"title": title[:1].upper() + title[1:]} if title else {})}
    for pattern, surface in ((_TODAY, "todays-note"), (_DICTATE, "dictate"), (_BOARD, "board-create")):
        if pattern.match(said):
            return {"intent": "navigate", "surface": surface}
    return None


def plan(parsed: dict) -> dict | None:
    """The line and the navigate event for one of these places, or None for any other surface."""
    surface = parsed["surface"]
    if surface not in LINES:
        return None
    line = LINES[surface]
    if surface == "doc-new" and parsed.get("title"):
        line = f"A new document, “{parsed['title']}”: press Create to start it."
    detail = {key: parsed[key] for key in ("url", "title") if parsed.get(key)}
    return {"line": line, "navigate": surface, **detail}
