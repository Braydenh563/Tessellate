"""`read_records` (L-chat-634, the owner 2026-12-13: "the ai should be able to do the same and better in the
same cool ui layouts"): the records engine (`composer_query`, lane Q) as a tool. The model asks the question in
words; the app reads it, runs it over the notebook's records and hands back the sentence, the rows and the
layout the page draws under the answer. The figures are the app's, the same as with no model (CHAT_PLAN
decision 75), and the model only writes around them. Reads only; private and binned notes are never read."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import note_recency
from tessellate.ai.tools._common import PREVIEW_CHARS, ToolError, ToolSpec, _clip, _readable
from tessellate.core import config as core_config
from tessellate.core import deps
from tessellate.core.database import Entry

#: Rows the model reads; the layout carries the page's own share (`answer_layout.MAX_ITEMS`).
MAX_ROWS = 40
#: Characters of the notes' own words over all the rows, shared out, and the least one row gets.
WORDS_CHARS = 1800
MIN_WORDS_CHARS = 60

KEEP_FIGURES = "These figures are the app's: keep them as they are. The page draws the rows under your answer."
#: The list is on the page already, so what the model owes is the other half of the ask.
MORE_ASKED = "The page already shows these notes, so do not list them again. Read each row's text and answer the rest of the request in two or three sentences, naming the notes you mean."

#: `api.chat_extra.record_events`, handed in when the chat route loads (`use_reader`): the engine's fetchers live
#: with the route, and an `ai` module reaching up into `api` would grow the import cycle (tests/test_complexity.py).
_reader: Callable[..., list[dict] | None] | None = None


def use_reader(reader: Callable[..., list[dict] | None]) -> None:
    global _reader  # noqa: PLW0603  # set once, at the route's import
    _reader = reader


def _rows(session: Session, result: dict) -> list[dict]:
    """The rows as the model reads them, with each note's own words: from titles alone it could say nothing of them."""
    keys = [c["key"] for c in result.get("columns") or [] if isinstance(c, dict) and c.get("key")]
    found = (result.get("rows") or [])[:MAX_ROWS]
    ids = [r["_note"] for r in found if r.get("_note") is not None]
    words = {e.id: _readable(e) for e in session.scalars(select(Entry).where(Entry.id.in_(ids)))} if ids else {}
    chars = max(MIN_WORDS_CHARS, min(PREVIEW_CHARS, WORDS_CHARS // max(1, len(ids))))
    return [
        {**{k: r.get(k) for k in keys}, **({"id": at, "text": _clip(words.get(at, ""), chars)} if (at := r.get("_note")) is not None else {})}
        for r in found
    ]


def _handed_over(session: Session, question: str, result: dict, said: str) -> dict:
    """The groups or the rows, the words that go with them, and what is left for the model to do."""
    groups = [{"key": g.get("key"), "count": g.get("count")} for g in result.get("groups") or []]
    if groups:
        return {"answer": said, "groups": groups, "note_to_model": KEEP_FIGURES}
    rows = _rows(session, result)
    return {
        #: The rows are below: said here as well, they cost twice and a small model copied the list out as its answer.
        "answer": said.split("\n", 1)[0] if rows else said,
        "rows": rows,
        "note_to_model": MORE_ASKED if rows and note_recency.more_than_a_list(question) else KEEP_FIGURES,
    }


def _read_records(session: Session, args: dict) -> dict:
    question = str(args.get("question") or "").strip()
    if not question:
        raise ToolError("Give the question in words, for example: the last 12 notes I wrote")
    if _reader is None:
        raise ToolError("The records reader is not loaded yet")
    now: datetime = core_config.user_now(deps.get_config()).replace(tzinfo=None)
    events = _reader(session, question, now=now, for_model=True)
    if not events:
        return {"found": False, "note_to_model": "That is not a records question: use search_notes or list_notes instead."}
    answer, *panels = events
    result = answer.get("result") or {}
    layout = next((e["layout"] for e in panels if isinstance(e.get("layout"), dict)), None)
    return {
        "found": True,
        **_handed_over(session, question, result, answer.get("delta") or ""),
        "total": result.get("total"),
        "has_more": len(result.get("rows") or []) > MAX_ROWS,
        **({"layout": layout} if layout else {}),
        "label": f"ph:table Read your records: {result.get('sentence') or question}"[:160],
    }


RECORDS_SPECS = (
    ToolSpec(
        "read_records",
        "The newest or last notes written, in order, as cards. Also notes per category, decisions or goals in a month, "
        "as a list or table. Ask in words; the app counts and the page shows the rows.",
        {"type": "object", "properties": {"question": {"type": "string", "description": "The ask in words, e.g. the last 12 notes I wrote"}}, "required": ["question"]},
        _read_records,
    ),
)
