"""Questions the keyword ranking answered with another subject (audit 1222 b1,
c1, a1): "lock a note" got the forgotten password, "set up a PIN" the
Favourites star, "uninstall" a delete with no export first.

A row is a pattern, the topic that answers it and the starts of that topic's
own sentences that do, so an answer cannot say what Help does not. A leaf:
`help_chat` reads the topic from it and `guide_lead` the lead.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class Row(NamedTuple):
    pattern: re.Pattern[str]
    topic: str
    starts: tuple[str, ...]
    #: Said before the sentences ("No."), and the Where line when the topic's own is another part of it.
    first: str = ""
    where: str = ""


def _row(pattern: str, topic: str, *starts: str, first: str = "", where: str = "") -> Row:
    return Row(re.compile(pattern, re.I), topic, starts, first, where)


_IMPORT = "Settings, Import & export"
#: Not a board's, a document's or a sketch's text, which have sizes of their own.
_NOT_BOARD = r"^(?!.*\b(?:board|map|canvas|sticky|sketch)\b)"

_SEVERAL = r"(?:several|multiple|many|a (?:few|lot of|bunch of)|lots of)"

ROWS: tuple[Row, ...] = (
    _row(r"\b(?:turn|switch|shut)\b.{0,12}\boff\b.{0,8}\bai\b|\b(?:turn|switch|shut)\b.{0,6}\bai\b.{0,6}\boff\b|\bdisable\b.{0,8}\bai\b", "models", "There is no single switch", "To keep a model connected"),
    _row(r"\b(?:stop|prevent|block)\b.{0,30}\b(?:send\w*|connect\w*|talking|going)\b.{0,30}\b(?:internet|online|web)\b",
         "privacy", "Settings, Privacy, Offline lock"),
    _row(r"\b(?:can|could|will)\b.{0,12}\b(?:other people|others|anyone|someone|somebody|my (?:boss|family|partner))\b"
         r".{0,20}\b(?:see|read|access|open)\b.{0,15}\bnotes?\b", "privacy", "Nobody else"),
    _row(r"^\W*(?:what|does anything|do my notes)\b.{0,15}\bleaves?\b.{0,8}\b(?:computer|machine|laptop|device)\b", "privacy", "The app sends no usage data", "That means web"),
    _row(r"\bweb search\b.{0,30}\b(?:send|share|upload|leak)\w*\b|\b(?:send|share)\w*\b.{0,30}\bnotes?\b.{0,30}\bweb search\b",
         "websearch", "Only your search words", first="No."),
    _row(r"^(?!.*\bpassword\b).*\block\b.{0,8}\b(?:a|one|this|single) note\b|\b(?:make|keep)\b.{0,12}\bnotes? private\b",
         "private-note", "Open the note's menu", "An export says"),
    _row(r"\b(?:set ?up|add|create|make|use)\b.{0,12}\bpin\b(?! (?:a|the|this|my|note|chat)\b)", "security", "Set up a PIN for this computer"),
    _row(r"\bun-?install\w*\b", "delete-data", "Uninstalling", "Take a copy first", where=_IMPORT),
    _row(r"\bdelete (?:my |the )?account\b", "delete-data", "There is no account", "To empty the notebook", where=_IMPORT),
    _row(_NOT_BOARD + r"(?!.*\bdocument\b).*(?:\b(?:text|font|writing|letters)\b.{0,10}\b(?:bigger|larger)\b"
         r"|\b(?:bigger|larger) (?:text|font)\b|\b(?:increase|enlarge)\b.{0,12}\b(?:text|font) size\b)",
         "accessibility", "Settings, Appearance has", where="Settings, Appearance"),
    _row(_NOT_BOARD + r".*\b(?:add|insert|make|create)\b.{0,8}\btables?\b", "markdown", "To add a table"),
    _row(r"\b(?:use|write|format)\w*\b.{0,12}\bmarkdown\b|^\W*what(?:'s| is) markdown\W*$", "markdown", "Notes and documents take Markdown"),
    _row(r"\b(?:merge|combine|join)\b.{0,20}\bnotes?\b", "merge-duplicate", "In Notes, choose Select", "Tidy, Near-duplicate notes"),
    _row(r"\bduplicate (?:a|this|my|the) note\b|\bmake a copy of (?:a|this|my) note\b", "merge-duplicate", "To duplicate a note"),
    _row(r"\bexport\b.{0,20}\bpdf\b|\bsave\b.{0,15}\bas (?:a )?pdf\b", "documents", "Download as and Print", "A note has no PDF"),
    _row(r"\b(?:export|download)\b.{0,8}\b(?:one|a|this|a single) note\b", "share-note", "Share a note"),
    _row(r"^\W*(?:(?:what|which) (?:are|is) (?:the |all the )?|show (?:me )?(?:the )?|list (?:the )?"
         r"|how do i (?:see|change|find) (?:the )?)?(?:keyboard )?(?:shortcuts|hot ?keys)\W*$", "shortcuts", "Press ? for the full list"),
    #: Acting on several notes leads with Select (L-general-4813).
    _row(rf"\btag\b.{{0,15}}\b{_SEVERAL} notes\b|\btags? (?:to|on) {_SEVERAL} notes\b", "notes-controls",
         "Select ticks notes", "The selection bar", where="Notes tab"),
    _row(rf"\b(?:move|delete|archive|bin|select|tick)\b.{{0,15}}\b{_SEVERAL} notes\b(?!.{{0,20}}\b(?:graph|board|map)\b)",
         "notes-controls", "Select ticks notes", "Its ... menu", where="Notes tab"),
    _row(r"\brename\b.{0,12}\bcategor", "manage-categories", "To rename a category"),
    _row(r"\b(?:delete|remove)\b.{0,12}\bcategor", "manage-categories", "To delete a category"),
    _row(r"\b(?:delete|remove)\b.{0,12}\b(?:chat|conversation)s?\b(?! history)", "chat-list", "Each chat's menu"),
    _row(r"\b(?:old|older|earlier|previous) versions?\b.{0,15}\bnote\b|\bnote history\b", "note-history", "A note's History", "Put back any earlier version"),
    _row(r"\b(?:cancel|stop|abort)\b.{0,15}\bdownload(?:ing|s)?\b", "model-downloads", "To cancel a model download"),
    _row(r"\bneedle\b", "needle", "Needle is the package", "It runs tools"),
    _row(r"\bplan mode\b|^\W*what(?:'s| is) (?:the )?plan(?: button)?\W*$", "plan-mode", "Plan mode is", "It needs a model"),
    _row(r"\bselect\b.{0,15}\b(?:many|multiple|several|more than one|all)\b.{0,8}\bnotes\b", "notes-controls", "Select ticks"),
    _row(r"^\W*how (?:do|can) i (?:draw|sketch)(?: something| a picture)?\W*$", "quick-sketch", "Quick sketch"),
    _row(r"\b(?:change|switch|set)\b.{0,6}\b(?:the )?(?:app(?:'s)? |interface |display )?language\b", "app-language",
         "The app's menus and help"),
    _row(r"\b(?:turn off|switch off|disable|stop)\b.{0,20}\b(?:auto(?:matic(?:ally)?)? )?filing\b",
         "filing-settings", "There is no switch that turns filing off", "Ask me when filing"),
    _row(r"\b(?:turn off|switch off|disable|stop|mute|silence)\b.{0,15}\bnotifications?\b", "notifications", "To quiet them"),
    _row(r"\bencrypt\b.{0,12}\b(?:everything|all|my (?:notes|notebook|data))\b", "encryption", "There is no switch that encrypts"),
    _row(r"\bkeep(?:ing)? in (?:every )?chat\b", "pinned-chat-context", "Keep in every chat", "A kept note rides"),
    _row(r"\b(?:turn on|enable|get|set up)\b.{0,15}\b(?:search by meaning|semantic search|meaning search)\b",
         "search-index", "Download search by meaning turns"),
)


def row(question: str) -> Row | None:
    """The first row whose pattern `question` matches."""
    text = " ".join((question or "").split())
    return next((r for r in ROWS if r.pattern.search(text)), None)


def topics(question: str, every: list[dict]) -> list[dict]:
    """The row's topic alone, or nothing."""
    found = row(question)
    return [t for t in every if found and t["id"] == found.topic]


def _said(lines: list[str], start: str) -> str:
    """The sentence that begins with `start`; a `start` in lower case is a
    clause inside one, said from there."""
    if start[:1].islower():
        clause = next((s[s.index(start):] for s in lines if start in s), "")
        return clause[:1].upper() + clause[1:]
    return next((s for s in lines if s.startswith(start)), "")


def lead(question: str, ranked: list[dict], sentences) -> tuple[str, dict] | None:  # noqa: ANN001
    """The row's lead for `question` over `ranked` (whose first topic is the
    row's), and what the composed answer should know: it says these sentences
    alone, under the row's own Where line."""
    found = row(question)
    if found is None or not ranked or ranked[0]["id"] != found.topic:
        return None
    lines = sentences(ranked[0]["body"])
    said = [_said(lines, start) for start in found.starts]
    text = " ".join(x for x in (found.first, *said) if x)
    return (text, {"alone": True, "where": found.where}) if any(said) else None
