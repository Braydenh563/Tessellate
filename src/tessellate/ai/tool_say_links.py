"""The addresses and row helpers the tool sayers build with (`tool_say`).

Moved out of `tool_say.py` for its size cap; `tool_say` imports every name here, so
`tool_say.link`, `tool_say.NOTES` and the rest still read.
"""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai import realise
from tessellate.ai.composer_frame import note_title
from tessellate.ai.open_work import GOALS  # noqa: F401  # one of the places this module names for its readers
from tessellate.ai.realise import cut_title

#: An app address for each kind of thing a tool names (router.js
#: `ROUTE_OBJECTS`, `ROUTE_TABS`, `ROUTE_LIBRARY`).
NOTES = "#/notes"
REMINDERS = "#/reminders"
GRAPH = "#/graph"
BOARDS = "#/library/boards"
SKILLS = "#/library/skills"
FILES = "#/library/files"
DOCUMENTS = "#/docs"
CHATS = "#/chat"
CONTACTS = "#/library/contacts"
TASKS = "#/notes/tasks"


def note_at(note_id: object) -> str:
    return f"#/notes/{int(note_id)}" if _number(note_id) else NOTES


def document_at(document_id: object) -> str:
    return f"#/docs/{int(document_id)}" if _number(document_id) else DOCUMENTS


def board_at(board_id: object) -> str:
    return f"#/library/board/{int(board_id)}" if _number(board_id) else BOARDS


def settings_at(section: str) -> str:
    return f"#/settings/{section}"


def _number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) or (isinstance(value, str) and value.isdigit())


def link(label: str, address: str) -> str:
    """A Markdown link whose words cannot close it early."""
    words = re.sub(r"[\[\]]", "", str(label)).strip() or "Open"
    return f"[{words}]({address})"


def _name(content: object) -> str:
    """A note's name in a row ("Untitled" for one with no words): the one reader's."""
    return note_title(content, size=60) or "Untitled"


def _gist(text: object, size: int = 90) -> str:
    """A note's first line after its heading: what a list row says of it."""
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    body = [ln for ln in lines[1:] if not ln.startswith(("#", "!["))]
    #: The first line a reader would see: one that renders as nothing (a
    #: "&nbsp;", a "<br>", a comment, an empty link, a rule) left a row reading
    #: "Note 64: · Hobbies" (L-chat-299).
    first = next((ln for ln in body if _seen(ln)), "")
    said = _table_gist(body[body.index(first):]) if first.startswith("|") else _seen(first)
    return cut_title(said, size) if said else ""


_RULE = re.compile(r"^(?:[\s:|]|-(?!-))*--[\s:|-]*$")


def _table_gist(lines: list[str]) -> str:
    """A table's rows as facts ("Marek £7,200; BuildRight £9,100"), never its
    header row: "| Builder | Quote |" said nothing of the quotes (L-chat-993)."""
    rows = []
    for ln in lines:
        if not ln.startswith("|"):
            break
        rows.append(ln)
    body = rows[2:] if len(rows) > 1 and _RULE.match(rows[1]) else [r for r in rows if not _RULE.match(r)]
    cells = [" ".join(c for c in (_seen(x) for x in r.strip("|").split("|")) if c) for r in body]
    return "; ".join(c for c in cells if c) or _seen(rows[0])


_INVISIBLE = re.compile(r"<!--.*?-->|<[^>]*>|&[a-z]+;|&#\d+;|\[\]\([^)]*\)|[​-‏⁠﻿]")


def _seen(line: str) -> str:
    """A body line as it reads once rendered, "" when nothing of it shows (no letter or digit)."""
    line = re.sub(r"^(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+|>\s*)", "", line)
    line = re.sub(r"[*_`]", "", _INVISIBLE.sub(" ", line))
    line = " ".join(line.split())
    return line if re.search(r"\w", line) else ""


def _note_row(note: dict, extra: str = "") -> str:
    """One note as a list row: its title linked, its first line, where it
    is filed."""
    text = note.get("content") or note.get("preview") or note.get("title") or ""
    #: "Uncategorised" is the lack of a filing, not a place a note is: no row says it (W10 B32).
    filed = note.get("category")
    if str(filed or "").strip().lower() in ("uncategorised", "uncategorized"):
        filed = None
    tags = [str(t) for t in note.get("tags") or []]
    gist = _gist(text) if note.get("content") else ""
    where = f": {gist}" if gist else ""
    where += f" · {filed}" if filed else ""
    where += f" · {', '.join('#' + t for t in tags[:3])}" if tags else ""
    return f"- {link(_name(text), note_at(note.get('id') or note.get('note_id')))}{where}{extra}"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    def cell(value: object) -> str:
        return str(value).replace("|", "/").replace("\n", " ").strip()

    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    return "\n".join([head, rule, *("| " + " | ".join(cell(v) for v in row) + " |" for row in rows)])


def _chips(*pairs: tuple[str, str]) -> str:
    return " · ".join(link(label, address) for label, address in pairs if address)


def _quoted(text: str, size: int = 400) -> str:
    """The words as a quote, a line of the quote per line of the text."""
    lines = [" ".join(ln.split()) for ln in str(text or "").splitlines() if ln.strip()]
    kept, used = [], 0
    for line in lines:
        if used + len(line) > size:
            kept.append(cut_title(line, max(20, size - used)))
            break
        kept.append(line)
        used += len(line)
    return "\n".join(f"> {ln}" for ln in kept)


def _when(raw: object) -> str:
    """"Monday 12 October at 9am" from an ISO time; "" when unreadable."""
    try:
        moment = datetime.fromisoformat(str(raw))
    except ValueError:
        return ""
    clock = f"{moment.hour % 12 or 12}{f':{moment.minute:02d}' if moment.minute else ''}{'am' if moment.hour < 12 else 'pm'}"
    return realise.localised_days(f"{moment.strftime('%A')} {moment.day} {moment.strftime('%B')} at {clock}")


def _plain(label: object) -> str:
    """A tool's own label as words: the icon name off, note numbers named."""
    text = re.sub(r"^(?:ph:[\w-]+|[^\w\s“\"']+)\s*", "", str(label or "")).strip()
    text = re.sub(r"#(\d+)", r"note \1", text)
    text = text.replace("→", "to")
    return text


def _sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".?:" else text + "."
