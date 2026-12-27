"""The marks a note's text carries, as patterns, for every reader that tells them from its words.

A shape read in one module only stays there. One read in two lives here, so the two cannot come to disagree about
what a fence or a list item is (`tests/test_one_source.py`).
"""

from __future__ import annotations

import re

from tessellate.core import task_line
from tessellate.core.lazyre import lazy_compile

#: The properties block at the very top.
FRONT_MATTER = lazy_compile(r"\A---\n.*?\n---\n", re.S)
#: A line that opens or closes a code block.
FENCE = lazy_compile(r"^\s*(?:```|~~~)")
#: Prefixes only, each bounded, so no two runs of spaces meet (a line of tabs once cost polynomial time). "## " before a heading's words, at the start of the text and at the start of a line.
HEADING_LEAD = lazy_compile(r"[ \t]{0,3}#{1,6}[ \t]+")
HEADING_MARK = lazy_compile(r"^\s{0,3}#{1,6}\s+")
#: "- " or "3. " before a list item's words.
LIST_MARK = lazy_compile(r"^\s*(?:[-*+]|\d{1,3}[.)])\s+")
#: A stripped line that is a list item, or a box with no bullet.
LIST_LINE = lazy_compile(r"(?:[-*+]|\d{1,3}[.)])\s|\[[ xX]\]")
#: A checkbox line, ticked or not: a bullet, then `[ ]` or `[x]`.
TASK_LINE = task_line.TASK
#: A link to a note, "](#/notes/12)", and its target alone.
NOTE_LINK = lazy_compile(r"\]\(#/notes/(\d+)\)")
NOTE_TARGET = lazy_compile(r"\(#/notes/(\d+)\)")
#: What opens the block `api/chat_attach` puts under a note that is mostly pictures: one line per picture, "- name:
#: shows <caption>; text in it: ...". The app's own reading of the person's picture counts as from the note (INBOX 725)
#: and is introduced as one, "The picture in **Sketches** shows ...", never as the person's sentence.
PICTURES_HEAD = "[Pictures in this note"
#: A capitalised word that follows a lower-case word or a comma is a name; one that opens a sentence may only be a word.
MID_SENTENCE_NAME = re.compile(r"(?<=[a-z,] )[A-Z][a-z]{2,}\b")


def address(note: dict) -> str:
    """The in-app address of what an answer names, by its own id; "" for a web page or a file with no page."""
    kind, own = str(note.get("kind") or "note"), note.get("source_id", note.get("id"))
    if own is None:
        return ""
    if kind == "document":
        return f"#/docs/{own}"
    if kind in ("board", "map"):
        return f"#/library/board/{own}"
    if kind in ("image", "file", "recording") and note.get("source"):
        return f"#/library/{kind}/{own}"
    return f"#/notes/{own}" if kind == "note" else ""


def linked(note: dict, text: str) -> str:
    """`text` as a link that opens the note."""
    where = address(note)
    return f"[{text.replace('[', '(').replace(']', ')')}]({where})" if where else text
