"""The lists, histories, writes and study sets of `tool_say`, said in words (L-chat-381, 395; split out of `tool_say.py` for its line cap)."""

from __future__ import annotations

import re

from tessellate.ai.realise import count_noun
from tessellate.ai.tool_say_links import (
    GRAPH,
    NOTES,
    _chips,
    _number,
    _table,
    board_at,
    document_at,
    link,
    note_at,
)

Said = tuple[str, str, str]


def _summary_line(r: dict) -> str:
    if "action" in r or "what" in r:
        return f"- {r.get('on') or r.get('day') or r.get('at') or ''} {r.get('what') or r.get('action') or ''}".rstrip()
    title = str(r.get("title") or "Untitled")
    #: Each thing links to its own page by kind; a kind with no page of its own stays plain.
    address = {"note": note_at, "meeting": note_at, "board": board_at, "map": board_at, "document": document_at}.get(str(r.get("kind")))
    shown = link(title, address(r["id"])) if address and _number(r.get("id")) else title
    return f"- **{shown}** ({r.get('kind') or 'item'}, {r.get('edited') or r.get('made') or ''})"


def _summary_lead(result: dict, rows: list) -> str:
    said = str(result.get("summary") or "").strip()
    if "counts" in result:
        #: "3 notes and 1 board" is what the tool counted; the window it was asked for follows.
        window = f" ({result['window']})" if result.get("window") else ""
        return f"I found {said}{window}." if rows and said else "Nothing matches that."
    return (said.rstrip(".") + ".") if said else ("Nothing matches that." if not rows else f"I found {count_noun(len(rows), 'thing')}.")


def _summary_said(result: dict, args: dict) -> Said:
    """The tool's own one-line summary, then what it listed (L-chat-381)."""
    rows = result.get("items") or result.get("boards") or result.get("events") or []
    lead = _summary_lead(result, rows)
    more = f"Showing {len(rows)} of {result['total_matching']}." if result.get("has_more") and _number(result.get("total_matching")) else ""
    body = "\n".join(_summary_line(r) for r in rows[:12] if isinstance(r, dict))
    return lead, f"{body}\n\n{more}" if more and body else body, ""


def _did(result: dict, args: dict) -> Said:
    """A write that says what it did, from its own label (rename_board, duplicate_board, export_note, set_setting)."""
    said = re.sub(r"^ph:[\w-]+ ", "", str(result.get("label") or "Done")).strip()
    extra = f"Saved to {result['path']}." if result.get("path") else ""
    chips = (("Open the board", board_at(result["board_id"])),) if _number(result.get("board_id")) else (("Open the note", note_at(result["note_id"])),) if _number(result.get("note_id")) else ()
    return said + ".", extra, _chips(*chips) if chips else ""


def _history_said(result: dict, args: dict) -> Said:
    """When a thing was made and how often it changed, then its newest changes."""
    address = {"note": note_at, "meeting": note_at, "board": board_at, "map": board_at, "document": document_at}.get(str(result.get("kind")))
    title = str(result.get("title") or "it")
    named = link(title, address(result["id"])) if address and _number(result.get("id")) else f"\u201c{title}\u201d"
    edits = int(result.get("edit_count") or 0)
    changed = f"edited {count_noun(edits, 'time')}, last on {result.get('last_edited')}" if edits else "never edited since"
    lead = f"Here is the history of {named}: made on {result.get('made')}, {changed}."
    return lead, "\n".join(_summary_line(e) for e in (result.get("events") or [])[:12] if isinstance(e, dict)), ""


def _records_said(result: dict, args: dict) -> Said:
    """The records engine's own sentence and rows (its markdown, links and all): the app wrote it, so it is said as written."""
    if not result.get("found"):
        return "That is not a records question.", "", ""
    lead, _, body = str(result.get("answer") or "").strip().partition("\n\n")
    return lead, body, ""


def _studying(result: dict, args: dict) -> Said:
    """A quiz or a deck started: how many, and the first question or card."""
    rows = result.get("questions") or result.get("cards") or []
    first = rows[0] if rows else {}
    quiz = bool(result.get("questions"))
    lead = f"{'Quiz' if quiz else 'Flashcards'} on {result.get('source') or 'your notes'}: {count_noun(len(rows), 'question' if quiz else 'card')}."
    return lead, f"**Q:** {first.get('question')}" if first else "", ""


_KIND_WORDS = {"person": ("person", "people", "people"), "place": ("place", "places", "places"), "project": ("project", "projects", "projects"),
               "organisation": ("organisation", "organisations", "organisations"), "": ("name", "names", "names")}


def _entities(result: dict, args: dict) -> Said:
    """The names the notebook found across notes (`list_entities`), most mentioned first."""
    one, many, plural = _KIND_WORDS.get(str(result.get("kind") or ""), _KIND_WORDS[""])
    rows = [r for r in result.get("entities") or [] if isinstance(r, dict)]
    if not rows:
        #: Only a model picks names out (`entities.suggest_entities`): with none, the notes may still name people (L-chat-993).
        return f"No {plural} have been picked out of your notes yet. The AI finds them as it reads each note.", "", _chips(("Open your notes", NOTES))
    lead = f"Your notes name {count_noun(len(rows), one) if len(rows) != 1 else 'one ' + one}, most mentioned first."
    table = _table([one.capitalize(), "Notes"], [[r.get("name"), r.get("notes")] for r in rows[:15]])
    return lead, table + (f"\n\nAnd {len(rows) - 15} more." if len(rows) > 15 else ""), _chips(("Open the graph", GRAPH))


_KIND_ASKED = (("person", r"\b(?:people|persons?|friends|colleagues|contacts)\b"), ("place", r"\bplaces\b"), ("project", r"\bprojects\b"), ("organisation", r"\b(?:organi[sz]ations|companies)\b"))


def read_args(tool: str, asked: str) -> dict:
    """The arguments a model-off read runs with: the kind of name the question lists ("my people" is persons)."""
    if tool != "list_entities":
        return {}
    return next(({"kind": kind} for kind, pattern in _KIND_ASKED if re.search(pattern, asked, re.I)), {})
