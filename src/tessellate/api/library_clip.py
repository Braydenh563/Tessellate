"""Library card text: the one-line preview clip and a note's first inline image.

Split out of `routes_library.py` (no behaviour change; the file-size ratchet).
`routes_library` imports these names back, so `from tessellate.api.routes_library
import _clip` still works.
"""

from __future__ import annotations

import re

from tessellate.entry.manager_text import (
    join_blocks,
    readable_embeds,
    strip_inline_markdown,
    unpictured,
)
from tessellate.entry.properties import strip as strip_properties

#: Enough of a thing to recognise it, not enough to render a card that scrolls.
PREVIEW_CHARS = 160

#: Heading/blockquote markers, stripped before the whitespace collapse below
#: erases the line starts they depend on. The frontend card renderer does
#: this same strip (app.js's `libraryCard`) for markers still at a real line
#: start, but a document's *second* heading: "## Introduction" partway
#: through the file: only reads that way before `" ".join(text.split())`
#: below turns every newline into a space; after that it is indistinguishable
#: from a mid-sentence "##". Reported directly: a document's preview showed
#: the raw `##`.
_MD_BLOCK_MARKER = re.compile(r"^(?:#{1,6}\s+|>\s?)", re.MULTILINE)
#: A code fence's own line (``` or ~~~ and its language): markers, not words.
#: The code between the fences stays; the opening line's `py` went with it.
_MD_FENCE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[^\n]*$", re.MULTILINE)

#: The rest of what a one-line preview must not show (the owner, with a
#: Library screenshot: "inline md characters show in the document
#: descriptions", the rows reading `[[# Girl with bell]]`, `**bold** and
#: *italic*` and `| Example Table | |------|`). In order: a table's rule
#: line goes whole; a list marker at the start of a line goes; a wiki link
#: becomes its title (the alias when it has one, the `#` of a heading link
#: dropped); a table's pipes become spaces; and any bold, underline or
#: strike marker `strip_inline_markdown` could not pair (a marker split by
#: the clip, or a run like `***`) goes on its own rather than surviving as
#: `Offline Links**:`.
#: **Spaces and tabs, never `\s`, in the two line-shaped patterns.** `\s`
#: crosses newlines, so at every line start `^\s*` swallowed all the blank
#: lines after it and failed, once per line: cubic in the run. Measured:
#: 500 blank lines in one note took 0.84 s, 1,000 took 6.5 s and 2,000 took
#: 49 s, in a single-worker server, on every Library list that clipped it.
#: Written so no two stars sit side by side with nothing between them: that
#: adjacency is what made a failed match on a long run of spaces quadratic.
_MD_TABLE_RULE = re.compile(
    r"^(?:[ \t]*\|)?(?:[ \t]*:?-{2,}:?[ \t]*\|)+[ \t]*(?::?-+:?[ \t]*)?\r?$", re.MULTILINE
)
#: With a task's box when it has one: "Passport", not "[ ] Passport".
_MD_LIST_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+(?:\[[ xX]\][ \t]+)?", re.MULTILINE)
_MD_WIKI_LINK = re.compile(r"\[\[#?\s*([^\]\n|]{1,300})(?:\|([^\]\n]{1,300}))?\]\]")
#: A bare pipe: the whitespace round it is folded by the `split()` below, and
#: `\s*\|\s*` was quadratic in a long run of whitespace.
_MD_TABLE_PIPE = re.compile(r"\|")
_MD_LOOSE_MARKER = re.compile(r"\*\*|__|~~|(?<!\w)\*(?=\w)|(?<=\w)\*(?!\w)")


#: How much of a note `_clip` reads, in lines up to this many characters. A
#: preview is 160 characters and every pass below only removes text, so the
#: opening few thousand always hold it, and a long document no longer costs
#: its whole length in eight regex passes per Library visit (audit
#: 2026-10-05, ARCH-11). Cut at a line end so no marker is split.
CLIP_WINDOW = 4000


#: A caption line followed by an image whose alt text is that same caption: a
#: sketch note. Kept as the caption alone, so the card does not say it twice.
_CAPTION_ECHO = re.compile(r"^([^\n!][^\n]{0,200})\n+!\[\1\]\([^)\n]{0,500}\)[ \t]*$", re.MULTILINE)


def _clip(text: str, limit: int = PREVIEW_CHARS) -> str:
    # A note's or document's `---` properties block is data about it, never
    # its opening words (GRAPH_PLAN, "After KG1 to KG9").
    text = _CAPTION_ECHO.sub(r"\1", readable_embeds(unpictured(strip_properties(text or ""))))
    if len(text) > CLIP_WINDOW:
        end = text.rfind("\n", 0, CLIP_WINDOW)
        text = text[: end if end > limit else CLIP_WINDOW]
    text = _MD_FENCE.sub("", _MD_TABLE_RULE.sub("", text))
    # Each line's own heading, quote or list marker goes as its kind is read,
    # and the blocks stay apart (`join_blocks`, INBOX 464): "oat milk · eggs",
    # not "oat milk eggs".
    text = join_blocks(text, strip=lambda line: _MD_LIST_MARKER.sub("", _MD_BLOCK_MARKER.sub("", line)))
    text = _MD_WIKI_LINK.sub(lambda m: (m.group(2) or m.group(1)).strip(), text)
    # An image-only note (a sketch, most often, but any note that's just a
    # pasted image works the same way) read as literal `![sketch](/media/
    # ...)` here: the graph's node labels had the identical bug and this is
    # the same fix, factored out so a third copy of it never has to happen.
    text = strip_inline_markdown(text)
    text = _MD_TABLE_PIPE.sub(" ", text)
    text = _MD_LOOSE_MARKER.sub("", text)
    text = " ".join(text.split())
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
