"""Shared plumbing for every tool module in this package: the error type,
the tool-spec shape, and the context-budget/lookup helpers every domain
module needs (`_require_note`, `_visible`, `_note_summary`, ...).

Split out of what used to be one 4,240-line `ai/tools.py` (ROADMAP.md §0/§4)
- every handler used to live in one file with these helpers at the top;
they're the one piece every domain module below depends on, so they had to
land somewhere with no dependency back on any of them.
"""

from __future__ import annotations

from collections.abc import Iterable
import contextlib
import contextvars
import json
import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Callable


from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from tessellate.ai import done_jobs
from tessellate.ai.provider import DEFAULT_CONTEXT_TOKENS
from tessellate.core.calendar_words import day_said
from tessellate.core import clock, deps, events, mcp_scope
from tessellate.repo import categories as categories_repo
from tessellate.repo import memberships
from tessellate.core.config import days_from_today, user_now
from tessellate.core.database import Category, EmbeddingRecord, Entry
from tessellate.entry import manager
from tessellate.entry import manager_text

__all__ = [
    "ONLINE_TOOLS",
    "off_pane",
    "proposer",
    "BROWSER_CONFIRMS",
    "ToolError",
    "ToolSpec",
    "PREVIEW_CHARS",
    "FULL_NOTE_CHARS",
    "_none_matched",
    "_page",
    "DEFAULT_LIST_LIMIT",
    "MAX_LIST_LIMIT",
    "DEFAULT_CONTEXT_TOKENS",
    "SEARCH_CONTEXT_SHARE",
    "SUMMARY_NOTE_LIMIT",
    "DOCUMENT_CHARS",
    "_clip",
    "_visible",
    "_readable",
    "_note_summary",
    "_undo_edit",
    "_require_note",
    "_READ_MORE",
    "_limit_arg",
    "_category_clause",
    "_since_days",
    "_since_clause",
    "_since_said",
    "_since_window",
    "written_on",
    "_span_not_category",
    "_refresh_embedding",
    "_keyword_context",
    "mark_outside",
    "outside_seen",
    "tainted_turn",
    "turn_tainted",
]

#: **Did this tool call hand the model text from outside?** (SEC-02, audit
#: 2026-10-05.) Set by every path that puts a clipped or imported note's
#: words, or an imported document's, into a tool result (`_readable`, the
#: whiteboard previews, the document reads); `execute_tool` opens a fresh
#: flag per call and reports it as `from_outside` on the result, which the
#: agent turns into the same taint a web search sets. A context variable,
#: not a parameter, so the dozens of handlers that render a note through
#: `_readable` are covered without each one remembering.
_OUTSIDE: contextvars.ContextVar[list[bool] | None] = contextvars.ContextVar("tool_outside", default=None)


def mark_outside() -> None:
    flag = _OUTSIDE.get()
    if flag is not None:
        flag[0] = True


def mark_outside_documents(session: Session, ids: Iterable[int]) -> None:
    """An imported document's title or words in a result taint the turn, as an imported note's do (SEC-02)."""
    if any(manager.document_came_from_outside(session, i) for i in ids):
        mark_outside()


#: Whether the agent turn running this call had already read outside text, so a tool that records who
#: proposed something (a suggested preference) can say so (L-chat-355). A context variable for the same
#: reason as `_OUTSIDE`: the handler's signature is the registry's, not the turn's.
_TURN_TAINTED: contextvars.ContextVar[bool] = contextvars.ContextVar("tool_turn_tainted", default=False)


def turn_tainted() -> bool:
    return _TURN_TAINTED.get()


@contextlib.contextmanager
def tainted_turn(flag: bool):
    token = _TURN_TAINTED.set(bool(flag))
    try:
        yield
    finally:
        _TURN_TAINTED.reset(token)


def outside_seen() -> contextvars.ContextVar[list[bool] | None]:
    """The variable itself, for `execute_tool` to open and close per call."""
    return _OUTSIDE


#: The tools that reach the internet: hidden until the web switch is on, grouped
#: "online" in Settings, Tools, and open-world to an MCP client.
ONLINE_TOOLS = frozenset({
    "web_search", "read_url",
    "browser_open", "browser_read", "browser_follow", "browser_find", "browser_back",
})

#: Their confirm sentences (merged into `tool_run`'s table).
BROWSER_CONFIRMS = {
    "browser_open": lambda a: f"Open {a.get('url', 'a web page')} in the panel",
    "browser_follow": lambda a: f"Follow link {a.get('link', '?')} on the open page",
}


class ToolError(ValueError):
    """A failure a tool means to explain, in words written for a reader.

    Every handler below raises this for the cases it anticipates, "there's no
    note with that id", "that tag is already in use". Those strings are safe to
    hand to the model and to show in the UI, because somebody wrote them for
    exactly that.

    A bare `ValueError` from somewhere inside a handler is the opposite: it is
    whatever `int("abc")` or a SQLAlchemy coercion happened to say, and its text
    is an internal detail. `execute_tool` distinguishes the two, which a single
    `except ValueError` could not. Subclassing `ValueError` keeps every existing
    caller that catches the base class working unchanged.

    `reason` is a cause a front end acts on without reading the words
    (`searxng_down`: the chip offers to start it, INBOX 1556).
    """

    def __init__(self, message: str = "", reason: str | None = None) -> None:
        super().__init__(message)
        self.reason = reason

    def result(self, name: str) -> dict:
        """The tool's result for this failure: the words, and the `reason` when given."""
        return {"error": f"{name}: {self}", **({"reason": self.reason} if self.reason else {})}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict  # JSON schema for the arguments
    handler: Callable[[Session, dict], dict]
    destructive: bool = False
    #: This tool's whole effect is to stop and wait for the user, so the agent
    #: loop ends the turn on it rather than feeding a result back and carrying
    #: on. `ask_user`, `run_skill`, `make_plan` and `compress_chat` all set
    #: this, and the flag exists rather than a name check so the loop reads
    #: as "why" instead of "which" (§33).
    ends_turn: bool = False
    #: Offered only to a skill that names it in its `tools`, never to a plain
    #: chat turn. The look-back tools exist to back four skills, and a schema
    #: every turn pays for is a cost a tool no one asks for by name cannot earn
    #: (the prompt budget in tests/test_prompt_budget.py).
    skill_only: bool = False


# --- context budget -------------------------------------------------------------
# A local model's window is small and a notebook is not. These caps are the
# whole reason the reading tools below are safe to hand to a model: without
# them, one `list_notes` on a 5,000-note notebook would push everything else, 
# the question included: out of the window.
#
# The rule: list calls return *previews* and say when they were capped, so the
# model pages deliberately instead of silently seeing a truncated notebook.
# Full text costs a `get_note` call, one note at a time.

PREVIEW_CHARS = 200
FULL_NOTE_CHARS = 4_000
DEFAULT_LIST_LIMIT = 10
MAX_LIST_LIMIT = 25

#: The share of the model's window one search may fill by default. Only the
#: default scales with the window, `MAX_LIST_LIMIT` still caps the result.
SEARCH_CONTEXT_SHARE = 0.15
SUMMARY_NOTE_LIMIT = 40
# Documents are long-form by definition, so they get a larger ceiling than a
# note: but still a ceiling: one document must not fill the whole window.
DOCUMENT_CHARS = 12_000


def _clip(text: str, length: int = 300) -> str:
    return text if len(text) <= length else text[: length - 1] + "…"


def _page(text: str, start, length: int, tool: str, field: str, ident: int) -> tuple[dict, str]:  # noqa: ANN001
    """One part of a long text from `start`, and how much of it that is, said for a person.

    "Read in full" came back over 4,000 of 274,000 characters with no way to ask for the next (audit 1222 B1)."""
    start = min(max(0, int(start or 0)), max(0, len(text) - 1))
    end = min(len(text), start + length)
    row: dict = {"content": text[start:end], "truncated": end - start < len(text)}
    if not row["truncated"]:
        return row, "in full"
    said = f"the first {end:,}" if not start else f"characters {start + 1:,} to {end:,}"
    row["part"] = f"This is {said} of {len(text):,} characters." + (
        f" Read on with {tool}({field}={ident}, start={end})." if end < len(text) else " That is the end."
    )
    return row, f"{said} of {len(text):,} characters"


#: How much text either side of a keyword hit travels with it. Enough that a
#: sentence has room either side of the word that matched; the selection
#: toolbar's own "how much travels with the selection" note (documents.js)
#: uses the same reasoning for the same reason, a hit with no surroundings
#: answers "is the word here" and not "what does it say here".
_KEYWORD_CONTEXT_RADIUS = 200

#: How many separate hits one call surfaces. A word that appears fifty times
#: in a long document is not usefully described by fifty snippets; three
#: locations is enough to show the model the shape of where it appears and
#: cheap enough that a caller can always ask read_document/read_file again
#: with a narrower query for one of them specifically.
_KEYWORD_CONTEXT_MAX_HITS = 3


def _keyword_context(
    text: str,
    needle: str,
    *,
    radius: int = _KEYWORD_CONTEXT_RADIUS,
    max_hits: int = _KEYWORD_CONTEXT_MAX_HITS,
    length: int = 0,
) -> str:
    """The text *around* where `needle` actually appears, not the start of
    the document: asked for directly, and a real gap rather than a
    misunderstanding of one that already existed: *"if the ai is searching
    for something, might keywords be flagged in certain pages of a file
    document in the actual document and/or extracted text, then it can use
    a tool or smth simpler to get the full text from those areas."*

    Before this, every search-result preview and every plain (no-embeddings)
    document/file read clipped from the *start* of the text, `_clip(text,
    N)`, regardless of where a match actually was. `_matches`/`ILIKE`
    correctly finds a document because the word is in it somewhere; the
    preview it hands the model is the document's opening paragraph, which,
    fifty pages away from the actual hit, may share nothing with it at all.
    `read_file`'s own full-text cap (`FILE_TEXT_CHARS = 2000`) makes this
    concrete: a vision-OCR'd multi-page scan easily runs past that from page
    two onward, so a keyword on page five was never reachable through this
    tool at all, however precisely `search_files` had already located it.

    Case-insensitive, matches merged when their windows overlap (a phrase
    that recurs two sentences apart reads as one passage, not two identical
    fragments with a gap between). Falls back to a plain head-of-text clip
    - `_clip`'s existing behaviour: when there is no needle or no match, so
    every caller can pass a query unconditionally and a document with none
    of the words in it still returns something rather than nothing.
    """
    cap = length or radius * (2 * max_hits + 1)
    plain = (needle or "").strip()
    if not plain:
        return _clip(text, cap)
    hay = text.lower()
    term = plain.lower()
    spans: list[tuple[int, int]] = []
    start = 0
    while len(spans) < max_hits:
        at = hay.find(term, start)
        if at == -1:
            break
        spans.append((max(0, at - radius), min(len(text), at + len(term) + radius)))
        start = at + len(term)
    if not spans:
        return _clip(text, cap)
    # Merge windows that overlap or sit back-to-back, so a term that recurs
    # close together reads as one continuous passage rather than two
    # snippets duplicating their middle.
    spans.sort()
    merged: list[list[int]] = []
    for lo, hi in spans:
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    parts = []
    for lo, hi in merged:
        piece = text[lo:hi].strip()
        prefix = "…" if lo > 0 else ""
        suffix = "…" if hi < len(text) else ""
        parts.append(f"{prefix}{piece}{suffix}")
    return "\n\n".join(parts)


def _visible(*extra):
    """The where-clause every reading tool starts from.

    Private notes are excluded here, once, rather than in each handler, 
    the same reasoning as `manager.readable_content`: a rule applied in one
    place can't be forgotten in the next path someone adds. A private note is
    kept out of retrieval (`search_manager._without_private`), so it must be
    kept out of the tools too, or the model reaches around the front door.
    """
    return (
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_private == False,  # noqa: E712
        #: Boards and maps are `Entry` rows too, but these are the *note*
        #: tools; the whiteboard tools read boards by their own queries.
        Entry.is_board == False,  # noqa: E712
        #: An outside client's token scoped to some notes (core/mcp_scope.py).
        *(() if (scoped := mcp_scope.current.get()) is None else (Entry.id.in_(scoped),)),
        *extra,
    )


def _listed(*extra):
    """What a list or a count holds: the visible notes less the archived ones (L-general-4803)."""
    return _visible(Entry.archived_at.is_(None), *extra)


def _readable(entry: Entry) -> str:
    """Non-private notes are stored in the clear, but go through the manager
    anyway so this can never be the path that hands back ciphertext. Also the
    one place a note's origin is noticed for the injection guard (SEC-02)."""
    if manager.came_from_outside(entry):
        mark_outside()
    return manager_text.readable_content(entry)


def _note_summary(
    session: Session, entry: Entry, chars: int = PREVIEW_CHARS, dates: list | None = None, also_in: list | None = None, marked: done_jobs.Marked | None = None
) -> dict:
    """What the model gets back about a note, enough to talk about it
    and to reference it in later tool calls.

    `dates` lets a caller looping over many rows (`list_notes`,
    `_summarize_notes`) pass in a pre-fetched, batched lookup instead of
    paying one `entry_dates` query per row: the N+1 ROADMAP.md Tier 1 item
    8 named. Left `None` for the single-note callers, which still fetch it
    themselves below; `also_in` the same, from `memberships.also_in_bulk`,
    and `marked`, what is done in the whole notebook, read once.
    """
    text = _readable(entry)
    clipped = _clip(text, chars)
    summary = {
        "id": entry.id,
        "content": clipped,
        "truncated": len(clipped) < len(text),
        "category": manager.category_name_for(session, entry),
        "tags": manager.entry_tags(entry),
        "pinned": entry.pinned,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }
    #: Its jobs that are done, beside its words and not in them, so an edit never writes the mark into the note.
    if finished := (marked or done_jobs.Marked(session)).quotes(entry.id, text):
        summary["done_since"] = finished
    #: Where else it is filed (L-world-class-695); the key is left out when there is none, so no note pays for it.
    if also_in is None:
        also_in = memberships.also_in_bulk(session, [entry]).get(entry.id, [])
    if also_in:
        summary["also_in"] = also_in
    # What the note's own "tomorrow" meant on the day it was written (§10A).
    # Without this the model reads "the deadline is next Friday" in a note
    # from March and answers about the Friday coming up.
    if dates is None:
        dates = manager.entry_dates(session, entry)
    if dates:
        #: With its distance from today (INBOX 441, "make sure the other
        #: agents like the popup and chat are aware of time relativity"): an
        #: ISO date alone left a small model to do the weekday arithmetic.
        today = user_now(deps.get_config()).date()
        summary["dates"] = [
            {
                "phrase": d.phrase,
                # "2026-10-09 15:00" when the note said a time with the day.
                "meant": d.at.strftime("%Y-%m-%d %H:%M") if d.precision == "minute" else d.at.date().isoformat(),
                "when": days_from_today(d.at.date(), today),
            }
            for d in dates
        ]
    return summary


def stamp(entry: Entry) -> dict:
    """What a write moves besides what it was asked to: when the note was last edited, and whether a person filed it."""
    return {"edited_at": entry.edited_at.isoformat() if entry.edited_at else None, "user_filed": bool(entry.user_filed)}


def stamped(back: dict, entry: Entry) -> dict:
    """An Undo's arguments with the stamp from before the write (`back`) and the time the write left."""
    back["left"] = entry.edited_at.isoformat() if entry.edited_at else None
    return back


def put_stamp(entry: Entry, back: object, found: datetime | None) -> None:
    """Give the note its stamp back, unless it was edited again since (`found`: when, before this Undo wrote)."""
    if isinstance(back, dict) and back.get("left") == (found.isoformat() if found else None):
        entry.edited_at = datetime.fromisoformat(back["edited_at"]) if back.get("edited_at") else None
        entry.user_filed = bool(back.get("user_filed"))


def missing_category(session: Session, name: str) -> bool:
    return not any(c.name.casefold() == name.casefold() for c in session.scalars(select(Category)))


def drop_if_empty(session: Session, name: str) -> None:
    """A category the undone act made goes again, when nothing is filed in it since."""
    row = next((c for c in session.scalars(select(Category)) if c.name.casefold() == name.casefold()), None)
    if row is None or session.scalars(select(Entry.id).where(Entry.category_id == row.id).limit(1)).first() is not None:
        return
    if any(categories_repo.library_ids_in(session, row.id).values()):
        return
    session.delete(row)
    session.commit()


def _undo_edit(session: Session, entry: Entry) -> dict:
    """The call that would put this note back the way it is right now.

    Captured *before* a write, and expressed as a tool call rather than a
    special-case endpoint: the UI hands it straight back to
    `POST /chat/tools/execute`, which is the same path the confirm button
    already uses. Roadmap §21 asks a skill to end in "a list the user can
    undo, rather than prose claiming something happened", this is the half
    that makes the list actionable.
    """
    return {
        "tool": "edit_note",
        "arguments": {
            "note_id": entry.id,
            "content": entry.content,
            "category": manager.category_name_for(session, entry),
            "tags": manager.entry_tags(entry),
        },
    }


def outside_agent() -> bool:
    """True inside a tool call an outside agent (an MCP client) made."""
    return events.current_actor().startswith(events.ACTOR_AGENT_PREFIX)


def _none_matched(newest: list[dict]) -> dict:
    """What a search with no match hands over: the newest notes to the app's own model, none to another app,
    which asked for one thing and was sent whatever was written last (audit 1222 C1)."""
    if outside_agent():
        return {"notes": [], "not_matches": "Nothing matched."}
    return {"notes": newest, "not_matches": "Nothing matched. These are the newest notes, not matches: do not report them as found."}


def outside_reminder_clauses(session: Session) -> list:
    """Where-clauses that leave a private space's reminders out of an outside
    agent's lists (L-general-524); empty for the owner's own AI."""
    if not outside_agent():
        return []
    from tessellate.core.database import Reminder
    from tessellate.entry import private_space

    private = private_space.private_space_ids(session)
    return [Reminder.workspace_id.notin_(private)] if private else []


def _real_ids(session: Session) -> str:
    """The newest ids that can be read, for the owner's own AI only; never a private note's."""
    ids = session.scalars(
        select(Entry.id).where(Entry.is_deleted.is_(False), Entry.is_private.is_(False)).order_by(Entry.id.desc()).limit(8)
    ).all()
    return f". The newest notes are ids {', '.join(map(str, ids))}; use one a list or search returned." if ids else ""


def _require_note(session: Session, args: dict, field: str = "note_id") -> Entry:
    entry = manager.get_entry(session, int(args[field]))
    #: Outside a token's scope reads as missing, so the client learns nothing.
    if entry is None or entry.is_deleted or not mcp_scope.in_scope(entry.id):
        #: A small model guesses ids and asks the same one again until the tool is taken away (L-chat-925).
        raise ToolError(f"No note with id {args.get(field)}" + ("" if outside_agent() else _real_ids(session)))
    if entry.is_private and outside_agent():
        # An outside agent (MCP) is not the owner's own AI: a private note
        # reads as missing, so its existence is not told (L-general-458).
        raise ToolError(f"No note with id {args.get(field)}")
    if entry.is_private:
        # Deliberately the same wording as a missing note in spirit, but
        # honest about why: the model should tell the user it can't see it,
        # not invent contents for it.
        raise ToolError(
            f"Note #{entry.id} is private, so it isn't available to the AI"
        )
    return entry


# Said on every list result. The model has no other way to know that what it
# is looking at is an excerpt, and a model that doesn't know will answer from
# half a note without hedging.
_READ_MORE = (
    f"These are previews, clipped to about {PREVIEW_CHARS} characters. "
    "Call get_note with a note's id to read it in full before quoting it."
)


def read_more(notes: list[dict]) -> dict:
    """`_READ_MORE`, when a note in the list was clipped. Said of three whole notes it sent a 1.5B to read them again,
    or was read out as the answer's last line (three runs of six, 2026-12-26)."""
    return {"how_to_read_more": _READ_MORE} if any(n.get("truncated") for n in notes) else {}


def board_top_z(session: Session, board_id: int | None) -> int:
    """The z a new drawing or card takes on a board: one over every stroke
    and card on it, frames aside (WHITEBOARD_PLAN decision 43: they stack in
    one order, and a new item lands on top, as `wbStackNewZ` does)."""
    from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch

    def here(col):  # noqa: ANN001, ANN202
        return col.is_(None) if board_id is None else col == board_id

    tops = [
        session.scalar(select(func.max(WhiteboardSketch.z)).where(here(WhiteboardSketch.board_id))),
        session.scalar(select(func.max(WhiteboardNode.z)).where(here(WhiteboardNode.board_id))),
        session.scalar(select(func.max(WhiteboardObject.z)).where(here(WhiteboardObject.board_id), WhiteboardObject.kind != "frame")),
    ]
    return max([0, *[t for t in tops if t is not None]]) + 1


def _limit_arg(args: dict, default: int, max_limit: int = MAX_LIST_LIMIT) -> int:
    """Clamp whatever the model asked for into the budget. A model that asks
    for 500 notes gets max_limit and is told so by `has_more`."""
    try:
        wanted = int(args.get("limit") or default)
    except (TypeError, ValueError):
        wanted = default
    return max(1, min(wanted, max_limit))


def _category_clause(session: Session, name: str):
    """Match a category by name, case-insensitively, without a join.

    An unknown name deliberately matches nothing rather than everything: the
    honest answer to "notes in Recipes" when there is no Recipes is zero.
    """
    import tessellate.ai.tools.names as names
    from tessellate.core.database import Category

    name = names.category(session, name)  # "Helth" is Health
    category_id = session.scalar(
        select(Category.id).where(func.lower(Category.name) == name.lower())
    )
    if category_id is None:
        if name == manager.UNCATEGORISED:
            return Entry.category_id.is_(None)
        return Entry.id.is_(None)  # matches nothing
    return memberships.in_category(category_id)


def _since_days(value) -> int | None:
    """`since` accepts a number of days ("7") or an ISO date ("2026-07-01").

    Models are inconsistent about which they send, and a tool that rejects one
    of them just burns a round. Anything unparseable means "no time filter"
    rather than an error, the same call, wider, beats no answer.
    """
    if value in (None, ""):
        return None
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        pass
    try:
        when = datetime.fromisoformat(str(value))
    except ValueError:
        #: The user's own words ("this week", "since Friday", "last month"),
        #: counted on their calendar by `ai/when.py` (AGENT_SKILLS_REFORM, the
        #: audit of arguments the app can compute): the model no longer has
        #: to work out which date "this week" began on.
        from tessellate.ai import when as when_words
        from tessellate.core.config import user_now as now_for

        return when_words.days_since(str(value), now_for(deps.get_config()))
    days = ((clock.utc().astimezone(when.tzinfo) if when.tzinfo else clock.wall()) - when).days
    return max(0, days)


def _since_window(value) -> tuple[datetime, datetime | None] | None:
    """The stored (naive UTC) bounds a `since` value names, the end None when it
    runs to now; None for no window. On the user's calendar (a "this week" note
    from Monday morning is in when it is Wednesday afternoon). A closed phrase
    ("last week") also stops at its end; "since ..." and a bare number run to
    now (INBOX 1778 b)."""
    days = _since_days(value)
    if days is None:
        return None
    from tessellate.ai import when as when_words
    from tessellate.core import config as cfg

    now = cfg.user_now(deps.get_config())
    text = str(value).strip().lower()
    closed = None if text[:1].isdigit() or text.startswith(("since", "from", "after")) else when_words.window(str(value), now)
    ends = [closed[1]] if closed and closed[1] < now - timedelta(minutes=1) else []
    first = datetime.combine(now.date() - timedelta(days=days), time.min, now.tzinfo)

    return clock.naive_utc(first), (clock.naive_utc(ends[0]) if ends else None)


#: **Written, or edited by a person; never `updated_at`** (L-chat-299): that
#: column moves on any UPDATE (an open bumps `access_count`, filing stamps
#: `filing_state`, a re-index), so "what did I write this week" listed seven
#: notes written months back and only opened or re-filed that week.
WRITTEN_OR_EDITED = (Entry.created_at, Entry.edited_at)


def _since_clause(value, columns: tuple = WRITTEN_OR_EDITED):
    """The date filter for a `since` value, or None: written (`created_at`) or
    edited by a person (`edited_at`) inside the window; `columns` narrows it
    (`(Entry.created_at,)` is written only)."""
    bounds = _since_window(value)
    if bounds is None:
        return None
    low, high = bounds
    return or_(*(and_(col >= low, col <= high) if high else col >= low for col in columns))


def _since_said(value) -> str:
    """The window a `since` value names, as words after "You wrote two notes":
    "this week", "since Friday", "in the last 7 days", "since 1 July"."""
    text = " ".join(str(value or "").split())
    if text.isdigit():
        return f"in the last {text} days"
    try:
        day = datetime.fromisoformat(text).date()
    except ValueError:
        lowered = text.lower()
        starts = ("this ", "last ", "since ", "in ", "on ", "during ", "over ", "from ", "after ", "between ", "today", "yesterday", "tonight")
        return lowered if lowered.startswith(starts) else f"in {lowered}"
    return f"since {_day_said(day)}"


def _day_said(day) -> str:
    """"3 October", with the year when it is not this one ("1 August 2025")."""
    return day_said(day, user_now(deps.get_config()))


def written_on(entry: Entry) -> str:
    """The day a note was written, on the user's calendar, said as `_day_said` says it."""
    made = entry.created_at
    if made is None:
        return ""
    made = clock.aware_utc(made)
    return _day_said(made.astimezone(user_now(deps.get_config()).tzinfo).date())


def _span_not_category(session: Session, args: dict) -> dict:
    """A model that puts a date phrase in `category` ("this week") meant
    `since`: with no such category the filter would match nothing and the
    answer would be "no notes". Moves the phrase over; a real category, or a
    name that is no span, is left alone."""
    from tessellate.core.database import Category

    name = str(args.get("category") or "").strip()
    if not name or args.get("since") or name == manager.UNCATEGORISED:
        return args
    if session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())) is not None:
        return args
    return {**args, "category": "", "since": name} if _since_days(name) is not None else args


def _refresh_embedding(session: Session, entry: Entry) -> None:
    """Content changed → the old vector is stale. Best effort, exactly
    like the entries routes: a failed embed never fails the change, 
    but it does get logged, so a backend that has stopped working is
    visible in Settings, Logs instead of silently degrading search."""
    try:
        session.execute(
            EmbeddingRecord.__table__.delete().where(
                EmbeddingRecord.entry_id == entry.id
            )
        )
        session.commit()
    except Exception as e:
        # Avoid catching BaseException (KeyboardInterrupt, SystemExit).
        # We catch Exception here because the embedding refresh touches both
        # DB (SQLAlchemyError) and potentially file/network (depending on backend).
        logging.getLogger("tessellate.embeddings").warning(
            "couldn't clear the stale vector for entry %s: %s", entry.id, e, exc_info=True
        )
        session.rollback()
        return
    deps.store_quietly(session, entry)





def graph_view_names() -> list[str]:
    """The names of the saved graph views, as the page last mirrored them (the find tools and Chat's find, `composer_kinds`)."""
    state = deps.get_config().get_preference("ui_state", {}) or {}
    try:
        names = json.loads(state.get("graph-view-names") or "[]")
    except (TypeError, ValueError):
        return []
    return [n for n in names if isinstance(n, str) and n.strip()] if isinstance(names, list) else []


def off_pane(name: str) -> str:
    """The Settings pane whose switch is holding `name` off (L-chat-363): the web tools sit under Web search."""
    config = deps.peek_config()
    web_on = config.get_preference("web_search_enabled", False) if config else False
    return "Web search" if name in ONLINE_TOOLS and not web_on else "Tools it can use"


def proposer() -> str:
    """Who is proposing this preference: an outside client by name, a turn that read outside text, or Atlas."""
    actor = events.current_actor()
    if actor.startswith(events.ACTOR_AGENT_PREFIX) and "@" in actor:
        return f"mcp:{actor.split('@', 1)[1]}"[:60]
    return "outside" if turn_tainted() else "atlas"
