"""Library card text: the one-line preview clip and a note's first inline image.

Split out of `routes_library.py` (no behaviour change; the file-size ratchet).
`routes_library` imports these names back, so `from tessellate.api.routes_library
import _clip` still works.
"""

from __future__ import annotations

import re

from tessellate.core import text_memo
from tessellate.entry.manager_text import (
    embed_only,
    embeds_named,
    extract_title,
    readable_embeds,
    remove_title,
    said_mid_sentence,
    unpictured,
)
from tessellate.entry.properties import strip as strip_properties
from tessellate.search.plain_line import plain_line

#: Enough of a thing to recognise it, not enough to render a card that scrolls.
PREVIEW_CHARS = 160

#: The longest first line a card shows as a title; a longer one is a paragraph, and is clipped into one.
TITLE_CHARS = 60


def title_and_preview(text: str, empty: str = "Empty note") -> tuple[str, str]:
    """A note's card title and the text its preview is clipped from: its own heading, else its first line, else
    (a first line longer than a title) its opening words. The first line is what the note is called everywhere
    else, and a card that ran on into the next paragraph read "Catch-up with Lena · We agreed to c"."""
    own = extract_title(text) if text else None
    if own:
        return embeds_named(own), remove_title(text)
    first, _, rest = strip_properties(text or "").strip().partition("\n")
    #: A note opening with an embed is called what it embeds, as everywhere else (L-ui-modernisation-9200).
    if embedded := embed_only(first):
        return embedded[:TITLE_CHARS], rest
    name = _clip(first)
    if rest.strip() and len(name) <= TITLE_CHARS and re.search(r"\w", name) and not _NOT_A_NAME.match(first.lstrip()):
        return name, "" if _clip(rest) == name else rest  # a sketch note: the caption, then its picture named by it
    return _clip(text)[:TITLE_CHARS] or empty, text


#: A first line that is part of something longer (a list, a table, a fence, a quote, a picture) names nothing alone.
_NOT_A_NAME = re.compile(r"(?:[-*+]|\d+[.)])\s|[|>!]|`{3}|~{3}|\$\$")


#: How much of a note `_clip` reads, in lines up to this many characters. A
#: preview is 160 characters and every pass below only removes text, so the
#: opening few thousand always hold it, and a long document no longer costs
#: its whole length in eight regex passes per Library visit (audit
#: 2026-10-05, ARCH-11). Cut at a line end so no marker is split.
CLIP_WINDOW = 4000


#: A caption line followed by an image whose alt text is that same caption: a
#: sketch note. Kept as the caption alone, so the card does not say it twice.
_CAPTION_ECHO = re.compile(r"^([^\n!][^\n]{0,200})\n+!\[\1\]\([^)\n]{0,500}\)[ \t]*$", re.MULTILINE)


#: Kept: a visit to the Library clips 1,200 texts, 0.1 ms each.
@text_memo.by_text(8192)
def _clip(text: str, limit: int = PREVIEW_CHARS) -> str:
    # A note's or document's `---` properties block is data about it, never
    # its opening words (GRAPH_PLAN, "After KG1 to KG9").
    text = _CAPTION_ECHO.sub(r"\1", readable_embeds(unpictured(said_mid_sentence(strip_properties(text or "")))))
    if len(text) > CLIP_WINDOW:
        end = text.rfind("\n", 0, CLIP_WINDOW)
        text = text[: end if end > limit else CLIP_WINDOW]
    text = plain_line(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _clip_plain(text: str, limit: int) -> str:
    """A log line's detail, clipped but never read as markdown.

    INBOX 426 (z): a settings record is ``key=value`` in Python's spelling,
    and `_clip` above strips emphasis, so the ``_find_`` in
    ``disabled_tools=['find_contradictions']`` went as italics and the
    Library printed "disabledtools=['findcontradictions']". Whitespace is
    still folded, so a multi-line detail stays one line of the feed.
    """
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


#: A pasted or dropped image lives as inline markdown in a note's own
#: content (`![alt](url)`), never as an Attachment, only a sketch's drawing
#: is stored that way. `thumb_by_entry` below only ever looks at Attachment
#: rows, so a note like that got no thumbnail at all: a sketch's card showed
#: its drawing and a pasted-image note's card showed nothing, which is the
#: exact inconsistency reported ("make sketches render the same as images").
#: Bounded, linear-scan character classes, no nested quantifiers, same
#: ReDoS-avoidance shape as every other content-scanning regex in this app.
_INLINE_IMAGE_URL = re.compile(r"!\[[^\]\n]{0,200}\]\(([^)\n\s]{1,500})\)")


def _first_inline_image_url(content: str) -> str | None:
    """The first image a note's *text* points at, if any, same URL shapes
    the note editor itself already renders inline (`isRenderableUrl` in
    notes-list.js: same-origin absolute paths or a plain `https://` link), so a
    thumbnail never appears here for something the note itself wouldn't
    have shown as a picture.
    """
    match = _INLINE_IMAGE_URL.search(content or "")
    if not match:
        return None
    url = match.group(1)
    if url.startswith("/") and not url.startswith("//"):
        return url
    if url.lower().startswith(("http://", "https://")):
        return url
    return None
