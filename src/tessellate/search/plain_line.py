"""Markdown as one line of plain words, for a Library card's preview and a search result's quote."""

from __future__ import annotations

import re

from tessellate.entry.manager_text import join_blocks, strip_inline_markdown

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
_MD_LIST_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(?:\[[ xX]\][ \t]+)?", re.MULTILINE)
_MD_WIKI_LINK = re.compile(r"\[\[#?\s*([^\]\n|]{1,300})(?:\|([^\]\n]{1,300}))?\]\]")
#: A bare pipe: the whitespace round it is folded by the `split()` below, and
#: `\s*\|\s*` was quadratic in a long run of whitespace.
_MD_TABLE_PIPE = re.compile(r"\|")
_MD_LOOSE_MARKER = re.compile(r"\*\*|(?<!\w)__|__(?!\w)|~~|(?<!\w)\*(?=\w)|(?<=\w)\*(?!\w)")


#: What only looks like markdown: code, a fence's or a span's, and a star between spaces ("2 * 3 * 4"). Its markers are
#: held as private-use characters while the rest is read, so `__init__` and `a ** 2` are quoted as written.
_MD_CODE = re.compile(r"^[ \t]*```[^\n]*\n(?:(?![ \t]*```)[^\n]*\n)*|`[^`\n]+`|(?<=[^\s*] )\*{1,2}(?= [^\s*])", re.MULTILINE)
_HOLD = str.maketrans({"*": "\ue000", "_": "\ue001", "~": "\ue002", "|": "\ue003"})
_LET_GO = str.maketrans({"\ue000": "*", "\ue001": "_", "\ue002": "~", "\ue003": "|"})


def plain_line(text: str) -> str:
    """`text` with its markdown read rather than shown, on one line."""
    text = _MD_CODE.sub(lambda m: m.group(0).translate(_HOLD), text)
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
    return " ".join(text.translate(_LET_GO).split())
