"""`read_records` (L-chat-634, the owner 2026-12-13: "the ai should be able to do the same and better in the
same cool ui layouts"): the records engine (`composer_query`, lane Q) as a tool. The model asks the question in
words; the app reads it, runs it over the notebook's records and hands back the sentence, the rows and the
layout the page draws under the answer. The figures are the app's, the same as with no model (CHAT_PLAN
decision 75), and the model only writes around them. Reads only; private and binned notes are never read."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.core import config as core_config
from tessellate.core import deps

#: Rows the model reads; the layout carries the page's own share (`answer_layout.MAX_ITEMS`).
MAX_ROWS = 40

#: `api.chat_extra.record_events`, handed in when the chat route loads (`use_reader`): the engine's fetchers live
#: with the route, and an `ai` module reaching up into `api` would grow the import cycle (tests/test_complexity.py).
_reader: Callable[..., list[dict] | None] | None = None


def use_reader(reader: Callable[..., list[dict] | None]) -> None:
    global _reader  # noqa: PLW0603  # set once, at the route's import
    _reader = reader


def _rows(result: dict) -> list[dict]:
    keys = [c["key"] for c in result.get("columns") or [] if isinstance(c, dict) and c.get("key")]
    return [{**{k: r.get(k) for k in keys}, **({"id": r["_note"]} if r.get("_note") is not None else {})} for r in (result.get("rows") or [])[:MAX_ROWS]]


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
    groups = [{"key": g.get("key"), "count": g.get("count")} for g in result.get("groups") or []]
    return {
        "found": True,
        "answer": answer.get("delta") or "",
        "total": result.get("total"),
        **({"groups": groups} if groups else {"rows": _rows(result)}),
        "has_more": len(result.get("rows") or []) > MAX_ROWS,
        "note_to_model": "These figures are the app's: keep them as they are. The page draws the rows under your answer.",
        **({"layout": layout} if layout else {}),
        "label": f"ph:table Read your records: {result.get('sentence') or question}"[:160],
    }


RECORDS_SPECS = (
    ToolSpec(
        "read_records",
        "Read rows from the notebook's records for a question in words. Newest notes, notes per category, "
        "decisions or goals in a month, as a list or table. The app counts; the page shows the rows.",
        {"type": "object", "properties": {"question": {"type": "string", "description": "The ask in words, e.g. the last 12 notes I wrote"}}, "required": ["question"]},
        _read_records,
    ),
)
