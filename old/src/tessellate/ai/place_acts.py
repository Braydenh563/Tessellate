"""Making things that start in a place of their own, not on an act card (L-chat-1112).

Each is a `navigate` act: the page opens where the thing is made, and the person's
own press there is the consent. Today's note opens (or starts) on the timeline, a
document asks for its title in the page's own dialog, a board with no name opens
the template gallery, a link to clip asks before the page is fetched, and
dictation is the chat box's microphone. (/undo is "undo that", `composer_cancel.undo_reply`.)
"""

from __future__ import annotations

import re

from tessellate.ai import background_asks, screensaver_asks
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

#: A part of the app by the name it goes by, smaller than a tab: (its names, the feature `revealFeature`
#: lands on, what is said). They opened whatever note held the word: "go to the bin" was the bin-day note (a1 1222).
_PARTS: tuple[tuple[str, str, str], ...] = (
    (r"(?:recycle |rubbish |recycling )?bin|trash(?: can)?|deleted notes", "library-bin", "Opening the Bin."),
    (r"archive|archived notes", "library-archived", "Opening the Archive."),
    (r"help|guide|help (?:page|panel|chat)|user guide|manual", "atlas-help", "Opening the Guide."),
    (r"(?:keyboard )?shortcuts|hotkeys", "shortcuts", "Opening the keyboard shortcuts."),
    (r"search|(?:the )?search (?:box|bar)|find", "finder", "Opening search."),
    (r"command palette|palette|commands", "palette", "Opening the command palette."),
    (r"import(?: (?:notes|files|settings|and export))?|import/export", "set-import-md", "Opening Import & export in Settings. Pick the files there."),
    (r"export(?: (?:notes|settings))", "set-export", "Opening Import & export in Settings."),
    (r"backups?(?: settings)?", "set-backups", "Opening backups in Settings."),
    (r"(?:theme|colou?rs?)(?: settings| picker)?", "set-theme", "Opening the theme in Settings."),
    (r"(?:font|text) size(?: settings)?", "set-typography", "Opening the text size in Settings."),
)
#: A pane of Settings: (its names, its key, its title).
_PANES: tuple[tuple[str, str, str], ...] = (
    (r"appearance", "appearance", "Appearance"), (r"(?:ai )?models?|ai", "models", "Models"), (r"privacy", "privacy", "Privacy"),
    (r"account|security|password", "account", "Account & security"), (r"profile", "preferences", "Profile"), (r"general", "general", "General"),
    (r"memory", "memory", "What it knows about you"), (r"skills?", "skills", "Skills"), (r"filing|pictures?|filing and pictures", "filing", "Filing and pictures"), (r"background (?:tasks|jobs)", "tasks", "Background tasks"), (r"templates?", "templates", "Templates"),
    (r"personas?", "personas", "Personas"), (r"logs?", "logs", "Logs"), (r"web search|web", "websearch", "Web search"), (r"packages", "extras", "Packages"),
    (r"about", "about", "About"), (r"data|import|export", "data", "Import & export"), (r"search|index", "searchindex", "Search and index"),
)
_GO = lazy_compile(_LEAD + r"(?:open(?: up)?|go to|take me to|show me|show|switch to|bring up|pull up|jump to|get to)\s+(?P<to>(?:the |my |your |app )?\S.*?)$", re.I)
_NEW_CHAT = lazy_compile(_LEAD + r"(?:(?:start|open|begin|make|create|have)\s+)?(?:a |an )?(?:new|fresh|another) (?:chat|conversation)$|^start (?:over|afresh|again)$", re.I)
_IMPORT = lazy_compile(_LEAD + r"import (?:my |some )?(?:notes|markdown(?: files| notes)?|files)$", re.I)


def _part(said: str) -> dict | None:
    """The part of the app a sentence goes to ("open backup settings", "go to the bin", "new chat")."""
    if _NEW_CHAT.match(said):
        return {"intent": "navigate", "surface": "reveal:chat-new", "line": "Starting a new chat. This one stays in your chats."}
    if _IMPORT.match(said):
        said = "open import"
    found = _GO.match(said)
    if not found:
        return None
    to = re.sub(r"^(?:the|my|your|app) ", "", found.group("to").lower())
    to = re.sub(r" (?:tab|page|view|screen|pane|section|window)$", "", to)
    for names, key, line in _PARTS:
        if re.fullmatch(names, to):
            return {"intent": "navigate", "surface": f"reveal:{key}", "line": line}
    pane = re.sub(r"^settings (?:for )?| settings$", "", to)
    if pane == to and to != "appearance":
        return None  # "open models" may be a note; "open model settings" and "open appearance" are not
    for names, key, title in _PANES:
        if re.fullmatch(names, pane):
            return {"intent": "navigate", "surface": f"reveal:settings:{key}", "line": f"Opening {title} in Settings."}
    return None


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
    return screensaver_asks.read(said) or background_asks.read(said) or _part(said)


def plan(parsed: dict) -> dict | None:
    """The line and the navigate event for one of these places, or None for any other surface."""
    surface = parsed["surface"]
    if parsed.get("line"):
        return {"line": parsed["line"], "navigate": surface, **({"scene": parsed["scene"]} if parsed.get("scene") else {})}
    if surface not in LINES:
        return None
    line = LINES[surface]
    if surface == "doc-new" and parsed.get("title"):
        line = f"A new document, “{parsed['title']}”: press Create to start it."
    detail = {key: parsed[key] for key in ("url", "title") if parsed.get(key)}
    return {"line": line, "navigate": surface, **detail}


def event(planned: dict) -> dict:
    """The event that opens the place a planned act names, for the page (`actNavigate`): the same with a model and without."""
    detail = {key: planned[key] for key in ("url", "title", "scene") if planned.get(key)}  # a link to clip, a document's title (L-chat-1112)
    return {"type": "navigate", "surface": planned["navigate"], **detail, **({"minutes": planned.get("minutes"), "tab": planned["tab"]} if planned.get("tab") else {})}
