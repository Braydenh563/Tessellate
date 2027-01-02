"""One note as a mind map: its title the centre, its headings and lists the branches.
"""

from __future__ import annotations
from tessellate.entry.board_state import _store_board_settings
from tessellate.entry.board_tree import _place_map_nodes, _record_map_creation
import re
from sqlalchemy.orm import Session
from tessellate.core import task_line
from tessellate.core.board_model import DEFAULT_MAP_LAYOUT
from tessellate.core.database import Entry
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.entry.properties import strip as strip_properties
from tessellate.entry.tagnames import without_tags
from tessellate.repo import whiteboard as whiteboard_repo


#: The most topics one `map_from_note` places: a map is meant to fit a screen,
#: and a note longer than this is read by its headings, not every line.
MAX_NOTE_MAP_NODES = 60


#: One quantifier each, and the rest trimmed in Python: nothing here can
#: backtrack over a long line of spaces.
_NOTE_LIST = re.compile(r"^(\s*)(?:[-*+]|\d{1,9}[.)])\s(.*)$")


_NOTE_HEADING = re.compile(r"^(#{1,6})\s(.*)$")


_NOTE_TICK = re.compile(rf"^\[{task_line.EITHER}\]\s")


#: A link's words keep no bracket and its target no bracket or parenthesis, so
#: each match attempt stops at the next "[" (CodeQL: "[" or "[](" repeated was
#: quadratic with `[^\]]*` and `[^)]*`).
_NOTE_LINK = re.compile(r"!?\[([^\[\]]*)\]\([^()\[\]]*\)")


def _clip(text: str, length: int) -> str:
    return text if len(text) <= length else text[: length - 1] + "…"


def _topic_text(text: str) -> str:
    """A line of Markdown as a topic's words: no emphasis, code, link or
    task marks, nor a heading's closing hashes."""
    text = _NOTE_TICK.sub("", text.strip()).rstrip("#").strip()
    text = _NOTE_LINK.sub(r"\1", text)
    text = re.sub(r"[*_`~]+", "", text).strip()
    return _clip(text, 120)


def _paragraph_topics(paragraphs: list[str], title: str) -> list[dict]:
    """A note with no headings or list items: one topic per paragraph, from its first sentence."""
    topics = []
    for para in paragraphs[:MAX_NOTE_MAP_NODES]:
        first = _topic_text(re.split(SENTENCE_END + r"\s", para, maxsplit=1)[0])
        if first and first != title:
            topics.append({"text": first, "children": []})
    return topics


def _outline_line(raw: str):
    """A note line as `(kind, level, text)`: "heading" or "item" with its level and words,
    or ("text", 0, line) for anything else."""
    heading = _NOTE_HEADING.match(raw.strip())
    item = None if heading else _NOTE_LIST.match(raw)
    if heading:
        return "heading", len(heading.group(1)), _topic_text(heading.group(2))
    if item:
        return "item", 10 + len(item.group(1).expandtabs(4)), _topic_text(item.group(2))
    return "text", 0, raw.strip()


def _hang_topic(stack: list, roots: list, level: int, text: str) -> None:
    """Add a topic under the nearest shallower one on the path, or as a root."""
    node = {"text": text, "children": []}
    while stack and stack[-1][0] >= level:
        stack.pop()
    (stack[-1][1]["children"] if stack else roots).append(node)
    stack.append((level, node))


def _outline_lines(lines: list[str]):
    """The classified lines of a note, code fences and blank lines left out."""
    fenced = False
    for raw in lines:
        if raw.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and raw.strip():
            yield _outline_line(raw)


def note_outline(content: str) -> tuple[str, list[dict]]:
    """A note as a map's outline: (title, the topics under it). Headings are
    branches by level, list items hang under the heading above them by
    indent; a note with neither gives one topic per paragraph."""
    title, roots, count = "", [], 0
    #: (level, node): headings down the current path; list items sit below
    #: the deepest heading at 10 + indent so they never outrank one.
    stack: list[tuple[int, dict]] = []
    paragraphs: list[str] = []
    for kind, level, text in _outline_lines(strip_properties(content or "").splitlines()):
        if kind == "heading" and not title and not roots:
            title = text
        elif kind == "text":
            paragraphs.append(text)
        elif count >= MAX_NOTE_MAP_NODES:
            break
        elif text:
            _hang_topic(stack, roots, level, text)
            count += 1
    if not roots:
        roots.extend(_paragraph_topics(paragraphs, title))
    if not title:
        title = _topic_text(paragraphs[0]) if paragraphs else ""
        roots = [r for r in roots if r["text"] != title]
    #: A title says what the map is about; the note keeps its tags (L-mindmap-8450).
    return without_tags(title), roots


def map_from_note_entry(db: Session, entry: Entry, name: str = "") -> tuple[Entry, int]:
    """One note as a mind map (OPEN row 566): its title the centre, a topic
    that opens the note, its headings and lists the branches. Shared by the
    note menu's Make a mind map and the agent's `map_from_note`. Raises
    ValueError when the note has nothing to map."""

    title, branches = note_outline(entry.content or "")
    if not branches:
        raise ValueError(f"Note #{entry.id} has no headings, list or paragraphs to make a map from.")
    name = _clip(name.strip() or title or f"Note {entry.id}", 100)
    board = Entry(content=f"# {name}", is_board=True)
    _store_board_settings(board, "map", DEFAULT_MAP_LAYOUT)
    whiteboard_repo.add_row(db, board)
    created = _place_map_nodes(db, board.id, [{"text": title or name, "note": entry.id, "children": branches}])
    _record_map_creation(db, board.id, name, f"map from note #{entry.id}, {len(created)} nodes", {"note_id": entry.id}, created)
    db.commit()
    db.refresh(board)
    return board, len(created)
