"""The sidecar behind a document's comments (audit 1102 DX24, audit 1028 D26).

A comment is still the inline `%%remark%%` in the file: it travels with the
text, with an export (as a footnote) and with a revision. What the file cannot
say is who wrote it, when, what was answered and whether it is settled, so that
lives here, one JSON list in `documents.threads`, never in the text.

Each record is `{id, key, author, at, text, replies, resolved, resolved_at,
target, line, own}`. `key` is the remark's text hash plus its place among
remarks that say the same thing; the browser derives it and matches records to
remarks (`docThreadsReconcile` in documents-comments.js), so a rename of the
words around a remark changes nothing. A resolved record has no remark in the
file any more (resolving removes it, as it always did); `target`, `line` and
`own` are what Reopen needs to put it back.

This module validates, and joins the lists of two copies when a sync finds
both changed (`together`). Otherwise the server never reads a thread for any decision,
so a hand-edited or hostile list can do no worse than be dropped to what fits
the shape and the caps below.
"""

from __future__ import annotations

import json
import re
from typing import Any

MAX_THREADS = 500
MAX_REPLIES = 100
MAX_TEXT = 2000
MAX_SHORT = 120
#: The whole list as stored. The caps above bound one item each, and together
#: they allow about 200 MB (500 threads x 100 replies x 2,000 characters), far
#: past what a document's comments are for; the PUT refuses a list over this.
MAX_TOTAL = 1_000_000


def _text(value: Any, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _reply(raw: Any) -> dict | None:
    if not isinstance(raw, dict):
        return None
    text = _text(raw.get("text"), MAX_TEXT)
    if not text.strip():
        return None
    return {"author": _text(raw.get("author"), MAX_SHORT), "at": _text(raw.get("at"), 40), "text": text}


def _thread(raw: Any) -> dict | None:
    if not isinstance(raw, dict):
        return None
    ident = _text(raw.get("id"), MAX_SHORT)
    if not ident:
        return None
    replies = raw.get("replies")
    kept = [r for r in (_reply(item) for item in replies[:MAX_REPLIES]) if r] if isinstance(replies, list) else []
    line = raw.get("line")
    return {
        "id": ident,
        "key": _text(raw.get("key"), MAX_SHORT),
        "author": _text(raw.get("author"), MAX_SHORT),
        "at": _text(raw.get("at"), 40),
        "text": _text(raw.get("text"), MAX_TEXT),
        "replies": kept,
        "resolved": raw.get("resolved") is True,
        "resolved_at": _text(raw.get("resolved_at"), 40),
        "target": _text(raw.get("target"), 400),
        "line": line if isinstance(line, int) and not isinstance(line, bool) and line > 0 else 1,
        "own": raw.get("own") is True,
    }


def clean(raw: Any) -> list[dict]:
    """The records that fit the shape, capped; anything else is dropped."""
    if not isinstance(raw, list):
        return []
    out = [t for t in (_thread(item) for item in raw[:MAX_THREADS]) if t]
    return out


def dump(threads: Any) -> str:
    """The column's text; an empty list is the empty string, as a new row has."""
    kept = clean(threads)
    return json.dumps(kept, separators=(",", ":")) if kept else ""


def too_large(threads: Any) -> bool:
    """Whether the list, once cleaned, would be stored over `MAX_TOTAL`."""
    return len(dump(threads)) > MAX_TOTAL


def load(stored: str | None) -> list[dict]:
    """The records a row holds. A row from before the column, or text that does
    not parse, reads as no threads rather than as an error on opening."""
    if not stored:
        return []
    try:
        return clean(json.loads(stored))
    except ValueError:
        return []


# --- two copies of one document ------------------------------------------------------

_HIGHLIGHTED = r"==([^=\n]+)==[ \t]?"
_REMARK = re.compile(r"[ \t]?%%[^%\n]*%%")


def together(kept: tuple[str, str], other: tuple[str, str]) -> tuple[str, str]:
    """(text, threads) of the copy of a document that stands, with the comments only the `other` copy had.

    Two computers changed one document and the later text wins (L-general-5501): the text it replaces is in History,
    but a comment is in no version, so it is carried over, its remark put back where it was, and the answers to one both
    have are joined. A comment removed on one computer comes back when the other changed the document too: nothing
    tells the two apart, and one too many is not one lost."""
    text, mine, theirs = kept[0], load(kept[1]), load(other[1])
    by_id, by_text = {t["id"]: t for t in mine}, {t["text"]: t for t in mine}
    for thread in theirs:
        same = by_id.get(thread["id"]) or by_text.get(thread["text"])
        if same is not None:
            new = [r for r in thread["replies"] if r not in same["replies"]]
            same["replies"] = sorted([*same["replies"], *new], key=lambda r: r["at"]) if new else same["replies"]
            continue
        mine.append(thread)
        if not thread["resolved"] and f"%%{thread['text']}%%" not in text:
            text = _put_back(text, other[0], f"%%{thread['text']}%%")
    if len(mine) > MAX_THREADS or too_large(mine) or (text, mine) == (kept[0], load(kept[1])):
        return kept
    return text, dump(mine)


def _bare(line: str) -> str:
    """A line without its remarks and highlights, by which two copies of it are matched."""
    return _REMARK.sub("", re.sub(_HIGHLIGHTED + r"(?=[ \t]?%%)", r"\1", line)).strip()


def _line_saying(lines: list[str], bare: str) -> int | None:
    return next((i for i, line in enumerate(lines) if bare and _bare(line) == bare), None)


def _marked(line: str, was: str, remark: str) -> str:
    """`line` with the remark after the words it was on in `was`, highlighted again; at its end when they are not in it."""
    words = re.search(_HIGHLIGHTED + re.escape(remark), was)
    if words and words[1] in line and "==" not in line:
        return line.replace(words[1], f"=={words[1]}== {remark}", 1)
    return f"{line} {remark}"


def _put_back(text: str, source: str, remark: str) -> str:
    """`remark` on the line of `text` it was on in `source`, by the words around it; at the end when that line is gone."""
    was, lines = source.split("\n"), text.split("\n")
    at = next((i for i, line in enumerate(was) if remark in line), None)
    if at is None:
        return text  # its remark was gone from there too
    if _bare(was[at]):
        found = _line_saying(lines, _bare(was[at]))
        if found is not None:
            lines[found] = _marked(lines[found], was[at], remark)
            return "\n".join(lines)
    else:
        found = _line_saying(lines, next((_bare(line) for line in reversed(was[:at]) if _bare(line)), ""))
        if found is not None:
            return "\n".join([*lines[:found + 1], remark, *lines[found + 1:]])
    return f"{text.rstrip()}\n\n{remark}\n" if text.strip() else remark
