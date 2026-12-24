"""A document's frontmatter, read for the list.

DOCUMENTS_PLAN Phase 3 item 4's second clause: "searchable from the Library's
filter". The Library reads its documents list to the end already, so the
filtering itself is client-side and costs no round trip; what it could not do
by itself is *see* the properties, because `_summary()` in
`api/routes_documents.py` deliberately sends a preview rather than a
document's content (a document runs to thousands of words). This module is the
one thing the list needed: a small, read-only parse of the frontmatter block,
whose result rides along on the row.

**Read-only, and that is the whole safety story.** The editable model, the one
that turns a keystroke in the properties panel into a list of `{from, to,
insert}` edits covering nothing but the value's own span, is in
`frontend/js/documents.js` between `DOC-FRONTMATTER-BEGIN` and
`DOC-FRONTMATTER-END`, and `tests/test_doc_frontmatter.py` runs it in node. It
is not duplicated here, and it must not be: two implementations of a *writer*
are two ways to reformat somebody's file. This one only ever reads, so the
worst it can be is incomplete, and an incomplete read shows a filter one key
short rather than a document one paragraph short.

The subset understood is the same one that model understands, and the same one
the editors in the plan's competitor table actually write: `---` on line 1,
`key: value` until the closing `---`, values that are scalars (quoted or not),
inline lists (`[a, b]`) or block lists (`- a` on the lines under the key).
Anything else is skipped rather than guessed at.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: A fence line: exactly three dashes and nothing but whitespace after them
#: (a CR too: a note saved with CRLF line ends splits on "\n" and keeps it).
#: Not `---` anywhere in the document, which is a horizontal rule; the only
#: thing that makes these three characters a fence is being the first line.
_FENCE = lazy_compile(r"^---[ \t\r]*$")

#: The key half of a `key: value` line. What YAML allows unquoted and what the
#: competitor editors write: letters, digits, underscores, dashes, dots, and
#: spaces inside but never at the ends. Kept character for character in step
#: with `DOC_FM_KEY` in documents.js, because a key this reads and that one
#: does not would be a filter offering a property the panel cannot edit.
#: **Split on the first colon, then check the key.** This was one regex,
#: `^([A-Za-z0-9_][A-Za-z0-9_.\- ]*?)[ \t]*:(.*)$`, and CodeQL was right about
#: it (#418, py/polynomial-redos): a lazy run of a class that includes spaces,
#: followed by another run of spaces, is quadratic on a line of spaces with no
#: colon, which is a line any document can contain. `str.partition` finds the
#: colon in one pass and this only has to say whether what precedes it is a
#: key, over a class with no repetition ambiguity in it at all.
_KEY_NAME = lazy_compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\- ]*$")


def _split_key(line: str) -> tuple[str, str] | None:
    """`("key", "the rest")`, or None when the line is not `key: value`."""
    head, sep, rest = line.partition(":")
    if not sep:
        return None
    head = head.rstrip(" \t")
    if not head or not _KEY_NAME.match(head):
        return None
    return head, rest


def _item(line: str) -> str | None:
    """The value of a block list item under a key (`  - value`), or None."""
    line = line.lstrip(" \t")
    return line[2 if line[1:2] in (" ", "\t") else 1 :] if line.startswith("-") else None


#: Bounds, because this runs per row of a list that can be the whole notebook.
#: A document with three hundred tags is not a document anybody filters by; it
#: is a document that would put three hundred options in one select and make
#: the control useless for every other document in the list. The caps are
#: generous enough that no real frontmatter meets them and small enough that a
#: pathological one cannot flood the filter.
MAX_KEYS = 40
MAX_VALUES_PER_KEY = 40

#: How far into a document the closing fence is looked for. Frontmatter is a
#: header; a "fence" four hundred lines down is a document that opens with a
#: horizontal rule, and reading the four hundred lines between them as
#: properties is the one failure mode this cannot be allowed to have.
MAX_FENCE_LINES = 200


def _quoted_end(text: str, at: int) -> int:
    """Where the quoted item starting at `at` ends (its comma or the end of the text), or -1: not one."""
    while at < len(text) and text[at].isspace():
        at += 1
    mark = text[at : at + 1]
    if mark not in ('"', "'"):
        return -1
    at += 1
    while at < len(text) and text[at] != mark:
        at += 2 if mark == '"' and text[at] == "\\" else 1
    at += 1
    while at < len(text) and text[at].isspace():
        at += 1
    return at if at == len(text) or text[at : at + 1] == "," else -1


def _list_items(text: str) -> list[str]:
    """The items of an inline `[a, "b, c"]` list: a quoted one keeps its commas."""
    items: list[str] = []
    at = 0
    while at < len(text):
        end = _quoted_end(text, at)
        if end < 0:
            comma = text.find(",", at)
            end = len(text) if comma < 0 else comma
        items.append(text[at:end])
        at = end + 1
    return [item for item in items if item]


def _unquote(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        inner = text[1:-1]
        #: `\"` and `\\` are the two escapes `entry/properties` writes in double quotes.
        return re.sub(r'\\(["\\])', r"\1", inner) if text[0] == '"' else inner
    return text


def _closing_fence(lines: list[str]) -> int:
    """The index of the closing fence of a leading block, or -1 when there is no closed block."""
    if not lines or not _FENCE.match(lines[0]):
        return -1
    for index in range(1, min(len(lines), MAX_FENCE_LINES + 1)):
        if _FENCE.match(lines[index]):
            return index
    return -1


def _block_list(lines: list[str], index: int, close: int) -> tuple[list[str], int]:
    """The `- item` lines under the key at `index`, and the index of the last line they used."""
    #: A key with no value on its own line and `- item` under it is a
    #: block list; a key with no value and nothing under it is a key
    #: with no value. The two are told apart by looking, which is the
    #: only way to tell them apart.
    values: list[str] = []
    look = index + 1
    while look < close:
        item = _item(lines[look])
        if item is None:
            break
        values.append(_unquote(item))
        look += 1
    return values, look - 1


def properties(text: str) -> dict[str, list[str]]:
    """`{key: [values]}` for the frontmatter block, or `{}` when there is none.

    A key with nothing after the colon comes back with an empty list rather
    than being dropped: the filter offers the key first, so a document with a
    `status:` nobody has filled in still *has* a status property. It simply
    matches no value.
    """
    lines = str(text or "").split("\n")
    close = _closing_fence(lines)
    if close == -1:
        return {}

    found: dict[str, list[str]] = {}
    index = 1
    while index < close:
        split = _split_key(lines[index])
        if not split:
            index += 1
            continue
        key, rest = split
        rest = rest.strip()
        values: list[str] = []
        if rest.startswith("[") and rest.endswith("]"):
            values = [_unquote(part) for part in _list_items(rest[1:-1])]
        elif rest:
            values = [_unquote(rest)]
        else:
            values, index = _block_list(lines, index, close)
        values = [value for value in values if value]
        if len(found) >= MAX_KEYS and key not in found:
            break
        found[key] = values[:MAX_VALUES_PER_KEY]
        index += 1
    return found


def block_end(text: str) -> int:
    """Where the body starts: the offset just past the closing fence's line,
    or 0 when the text opens with no closed block."""
    source = str(text or "")
    if not source.startswith("---"):
        return 0
    lines = source.split("\n")
    if not _FENCE.match(lines[0]):
        return 0
    offset = len(lines[0]) + 1
    for index in range(1, min(len(lines), MAX_FENCE_LINES + 1)):
        line = lines[index]
        if _FENCE.match(line):
            return min(len(source), offset + len(line) + 1)
        offset += len(line) + 1
    return 0


#: What makes a span or token a path or identifier rather than words: a backslash, a slash with a
#: dot or a second slash, a dotted or snake_case name, a wildcard, a drive (L-chat-718).
_PATHLIKE = lazy_compile(r"\\|[A-Za-z]:|\*|\w_\w|[A-Za-z]\.[A-Za-z]|/[^/\s]*/|\w/[^/\s]*\.\w")
_SPAN = lazy_compile(r"`([^`\n]*)`")
#: A bare path outside a span ("C:\Users\me", "src/app/main.py"): stricter, since a bare "e.g." or "github.com" is a word.
#: Anchored at a token start: unanchored, a long run with no spaces (base64) was quadratic (deep audit N-1).
_TOKEN = lazy_compile(r"(?<!\S)(?:[^\s\\]*\\\S*|[^\s/]+/[^\s/]+/\S+)")


def prose(text: str) -> str:
    """`text` with its path-like code spans and path-like bare tokens blanked (L-chat-718, the owner 2026-12-14).

    "uni classes" was answered from a document whose only hit was "Classes" in a registry path in
    inline code. A path or an identifier is a name for a machine, not a word of the person's, so
    matching reads past it. A span with plain words ("`git rebase`") is still prose."""
    text = _SPAN.sub(lambda m: " " if _PATHLIKE.search(m.group(1)) else m.group(0), text or "")
    return _TOKEN.sub(" ", text)


def with_filed(text: str, filed: dict) -> dict:
    """What a listed document is filed under (`library_meta.shown`), for its card; and `properties`, which the list's
    filter offers, with what was set on it from outside its text beside what its front matter says."""
    pairs = properties(text)
    outside = [("category", filed["category"]), *(("tags", tag) for tag in filed["tags"]), *filed["properties"].items()]
    for key, value in outside:
        if value and value not in pairs.get(key, []):
            pairs.setdefault(key, []).append(value)
    return {"tags": filed["tags"], "category": filed["category"], "properties": pairs}
