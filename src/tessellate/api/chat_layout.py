"""Which answer layout a chat answer carries (L-chat-633; the shape is `ai/answer_layout.py`).

Read from what the turn already computed, never from the words a model wrote, so the block is the
same with the model on or off (CHAT_PLAN decision 75: it assists the answer, it never replaces it):

- a counted answer whose rows each name a note ("my longest notes") is a **table**, note and figure;
- the newest notes ("show me the last 12 notes I wrote") are **cards**, in the answer's order;
- a records answer said as a list (`composer_query.published`) is cards when its rows are notes in the
  default columns, else a table of its columns (counts by two or more groups a table of them), sent with the answer (`records_events`) and never again
  as the turn settles (two card blocks for one list, hub 2026-12-13). One already said as a markdown
  table in the words carries no second one.

The Statistics tiles stay `reply_panel`'s ("statistics"), which reads the live page.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from tessellate.ai import answer_layout
from tessellate.api.chat_request import _event
from tessellate.core import note_words
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import UNCATEGORISED
from tessellate.core.calendar_words import localised_days

if TYPE_CHECKING:
    from tessellate.api.chat_request import _StreamRequest, _Turn

_NOTE_LINK = re.compile(r"#/notes/(\d+)")
_MD_TABLE = re.compile(r"^\|.*\|\s*$", re.M)
#: The columns a note card says itself (title, date, category, words, tags): rows of these are cards, unless they are
#: ranked by a figure ("my longest notes"), which is read down a table.
_CARD_COLUMNS = {"date", "title", "category", "words", "tags"}

#: What a counted row's figure is, by the answer's kind; any other kind's is a count.
_FIGURE = {"longest-notes": "Words", "shortest-notes": "Words", "word-count": "Words", "most-linked": "Links"}

#: A layout for a list of one is the sentence again: two or more earn a block.
_AT_LEAST = 2


def _table(stats: dict) -> dict | None:
    rows = [f for f in stats.get("facts") or [] if isinstance(f, dict) and isinstance(f.get("id"), int) and f.get("label")]
    if len(rows) < _AT_LEAST:
        return None
    figure = _FIGURE.get(str(stats.get("kind") or ""), "Count")
    columns = [{"key": "note", "label": "Note"}] + ([{"key": "figure", "label": figure, "align": "end"}] if any(isinstance(f.get("count"), int) for f in rows) else [])
    return answer_layout.table(f"{len(rows)} notes", columns, [{"note": f["label"], "figure": f.get("count", ""), "id": f["id"]} for f in rows])


def _written(stored) -> str:  # noqa: ANN001
    """The day a stored (UTC) moment fell on for the person, as words: the answer above says their day."""
    when = loaded_users_clock(stored)
    return localised_days(f"{when.day} {when:%B %Y}")


def _meta(out) -> str:  # noqa: ANN001
    #: The row's own count when the list sent one, else the words of its text, marks off (the card's `wordCount`).
    words = out.word_count or note_words.count(out.content or "")
    when = _written(out.created_at) if getattr(out, "created_at", None) else ""
    return " · ".join(x for x in (out.category if out.category != UNCATEGORISED else "", when, f"{words:,} {'word' if words == 1 else 'words'}" if words else "") if x)


def _cards(session: Session, answer_text: str) -> dict | None:
    return _cards_of(session, [int(n) for n in _NOTE_LINK.findall(answer_text or "")])


def _outs(session: Session, note_ids: list[int]) -> list:
    """The notes a block names, as the notes list reads them: public, present, in the given order."""
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle
    from tessellate.repo import notes as notes_repo

    ids = list(dict.fromkeys(note_ids))[: answer_layout.MAX_ITEMS]
    entries = [e for e in (notes_repo.find(session, i) for i in ids) if e is not None and not e.is_deleted and not e.is_private]
    return to_out_bulk(session, entries) if entries else []


def _name(out) -> str:  # noqa: ANN001
    from tessellate.ai.study import title_of  # composer_frame.note_title's reader, outside the composer boundary

    return out.title or title_of(out.content or "").rstrip(":").rstrip() or "A note"


def _cards_of(session: Session, note_ids: list[int]) -> dict | None:
    outs = _outs(session, note_ids)
    if len(outs) < _AT_LEAST:
        return None
    items = []
    for out in outs:
        _, _, body = (out.content or "").strip().partition("\n")
        items.append({"id": out.id, "title": _name(out), "meta": _meta(out), "snippet": (out.gist or body.strip())[:180]})
    return answer_layout.cards(f"{len(items)} notes", items)


def _noted(prepared: dict) -> list[int]:
    """The ids of the notes the turn read, in its order (not a document, a file or a board)."""
    return [n["id"] for n in prepared.get("notes") or [] if isinstance(n, dict) and isinstance(n.get("id"), int) and not n.get("kind")]


def _timeline(session: Session, prepared: dict) -> dict | None:
    """The notes a date question's window holds, by the day each was written, oldest first as time runs."""
    outs = sorted(_outs(session, _noted(prepared)), key=lambda o: o.created_at)
    if len(outs) < _AT_LEAST:
        return None
    return answer_layout.timeline(f"{len(outs)} notes", [{"at": loaded_users_clock(o.created_at).date().isoformat(), "label": _name(o), "id": o.id} for o in outs])


def _record(session: Session, prepared: dict) -> dict | None:
    """The facts of the one note a question named: when it was written, where it is filed, how long it is."""
    outs = _outs(session, _noted(prepared))
    if len(outs) != 1:
        return None
    out = outs[0]
    words = out.word_count or note_words.count(out.content or "")
    facts = [("Written", _written(out.created_at)), ("Category", "" if out.category == UNCATEGORISED else out.category),
             ("Tags", ", ".join(out.tags or [])), ("Words", words)]
    return answer_layout.record(_name(out), [{"label": k, "value": v} for k, v in facts if v], out.id)


def _result(prepared: dict) -> tuple[dict, str] | None:
    for event in prepared.get("early_events") or []:
        if isinstance(event, dict) and isinstance(event.get("result"), dict):
            return event["result"], str(event.get("delta") or "")
    return None


def sent(prepared: dict) -> list[dict]:
    """The layout events the turn's own early events already carry."""
    return [e for e in prepared.get("early_events") or [] if isinstance(e, dict) and e.get("panel") == "layout"]


def _records(session: Session, result: dict, said: str) -> dict | None:
    """The block for a records answer (`composer_query.published`, L-chat-634), the same with a model on or off."""
    if _MD_TABLE.search(said):
        return None  # said as a table already: no second one
    groups = [g for g in result.get("groups") or [] if isinstance(g, dict)]
    if groups:
        #: A line a group in the words is the table already, as one drawn in them is.
        listed = said.count("\n- ") >= len(groups)
        return _groups_table(result, groups) if len(groups) >= _AT_LEAST and not listed else None
    return _rows_block(session, result)


def _rows_block(session: Session, result: dict) -> dict | None:
    rows = [r for r in result.get("rows") or [] if isinstance(r, dict)]
    columns = [c for c in result.get("columns") or [] if isinstance(c, dict) and c.get("key")]
    if len(rows) < _AT_LEAST:
        return None
    if ids := _card_ids(result, columns, rows):
        return _cards_of(session, ids)
    return _records_table(result, columns, rows)


def _card_ids(result: dict, columns: list[dict], rows: list[dict]) -> list[int]:
    """The rows' note ids when every row is a note said in a card's own columns, else none."""
    ids = [r["_note"] for r in rows if isinstance(r.get("_note"), int)]
    cardable = result.get("table") == "notes" and not result.get("ranked") and len(ids) == len(rows) and {c["key"] for c in columns} <= _CARD_COLUMNS
    return ids if cardable else []


def _records_table(result: dict, columns: list[dict], rows: list[dict]) -> dict:
    columns = sorted(columns, key=lambda c: c["key"] == result.get("ranked"))  # the figure they are ranked by ends each row
    cols = [{"key": c["key"], "label": str(c.get("header") or c["key"]), **({"align": "end"} if c.get("type") == "number" else {})} for c in columns]
    noun = result.get("noun") or ["row", "rows"]
    kinds = {c["key"]: c.get("type") for c in columns}
    return answer_layout.table(f"{len(rows)} {noun[-1]}", cols, [{**{c["key"]: _cell(r.get(c["key"]), kinds[c["key"]]) for c in cols}, **_row_id(r)} for r in rows])


def _grouped_by(result: dict) -> str:
    """What the groups are: "week" for a week of the day a note was made ("week:created_at")."""
    return str(result.get("group") or "group").partition(":")[0]


def _groups_table(result: dict, groups: list[dict]) -> dict:
    label = _grouped_by(result).replace("_", " ").capitalize()
    noun = (result.get("noun") or ["", "Count"])[-1].capitalize()
    columns = [{"key": "key", "label": label}, {"key": "count", "label": noun, "align": "end"}]
    return answer_layout.table(str(result.get("sentence") or "").rstrip(":"), columns, [{"key": g.get("key"), "count": g.get("count")} for g in groups])


#: A grouped table's groups, as its count cards name them.
_NONE = "None"
_GROUP_SAID = {"week": "Weeks", "month": "Months", "tags": "Tags", "category": "Categories"}


def _group_tiles(result: dict) -> dict | None:
    """The count cards under a per week, month, tag or category table (L-chat-3672): how much, how many groups,
    and the biggest one; the average a week or month over the groups that hold something."""
    by = _grouped_by(result)
    groups = [g for g in result.get("groups") or [] if isinstance(g, dict) and isinstance(g.get("count"), int)]
    if by not in _GROUP_SAID or len(groups) < _AT_LEAST or result.get("agg", "count") != "count":
        return None
    noun = (result.get("noun") or ["", "Count"])[-1].capitalize()
    #: The notes filed nowhere are a row of the table, and no tag or category.
    named = [g for g in groups if g.get("key") != _NONE] or groups
    #: A note can carry several tags, so only the records' own total counts them once.
    total = result.get("total") if isinstance(result.get("total"), int) else sum(g["count"] for g in groups)
    return answer_layout.tiles("", _group_items(by, noun, total, groups, named))


def _group_items(by: str, noun: str, total: int, groups: list[dict], named: list[dict]) -> list[dict]:
    """The cards themselves: `named` leaves out the records filed nowhere."""
    top = max(named, key=lambda g: g["count"])
    items = [{"label": f"All {noun.lower()}" if by == "tags" else noun, "value": total}, {"label": _GROUP_SAID[by], "value": len(named)},
             {"label": f"Most in one {by.removesuffix('s')}", "value": top["count"], "line": str(top.get("key"))}]
    if by in ("week", "month"):
        items.append({"label": f"Average a {by}", "value": f"{sum(g['count'] for g in groups) / len(groups):.1f}".removesuffix(".0")})
    return items


def _blocks(result: dict, layout: dict | None) -> list[dict]:
    """The records answer's `panel` events: its block, and under a grouped table the count cards."""
    return [answer_layout.event(b) for b in map(answer_layout.clean, (layout, _group_tiles(result))) if b]


def _row_id(row: dict) -> dict:
    return {"id": row["_note"]} if isinstance(row.get("_note"), int) else {}


def layout_for(session: Session, prepared: dict, answer_text: str, *, named: bool = True) -> dict | None:
    """The block this answer carries, or None. `named`: the person's words named the note (it was not attached by hand)."""
    if not answer_text:
        return None
    if found := _result(prepared):
        #: The records reader's own events already carry its block (`chat_extra.record_events`).
        return None if sent(prepared) else _records(session, *found)
    stats = prepared.get("stats")
    #: The stats table goes with the stats' own answer: an early reader's ("which notes have I neglected the
    #: longest", the advice) is not the notes ranked by length the stats worked out beside it.
    if isinstance(stats, dict) and prepared.get("early_events") is None and (block := _table(stats)):
        return block
    mode = str(prepared.get("search_mode") or "")
    if mode.endswith("recent"):
        return _cards(session, answer_text)
    if mode == "window":
        return _timeline(session, prepared)
    return _record(session, prepared) if mode == "attached" and named else None


def _listed_alone(tools_run: list) -> list[int]:
    """The notes a model's turn listed, when listing them was all it did: `list_notes` draws the cards `read_records` draws
    (L-chat-7741). A list read on the way to another tool, or a later page of the walk, draws none."""
    if not all(tool == "list_notes" for tool, _, _ in tools_run) or not tools_run or tools_run[0][1].get("offset"):
        return []
    return [i for _, _, seen in tools_run for i in seen]


def layout_events(session: Session, prepared: dict, answer_text: str, *, named: bool = True) -> list[dict]:
    """The stream's `panel` events for the block, sent as the turn settles."""
    found = _result(prepared)
    if found and (sent(prepared) or any(isinstance(e, dict) and e.get("panel") == "ranking" for e in prepared.get("early_events") or [])):
        return []  # the records reader's own events carry the block and its count cards
    return _blocks(found[0] if found else {}, layout_for(session, prepared, answer_text, named=named))


_BULLET = re.compile(r"^- \[[^\]]*\]\(#/notes/(\d+)\)[^\n]*$")


def lead(layout: dict | None, said: str) -> str | None:
    """The one-line lead of an answer that lists notes in words and again as the cards (L-chat-641): the
    words once the cards draw, or None when the words are anything but that lead and a bullet a card each."""
    if not layout or layout.get("kind") != "cards":
        return None
    head, _, rest = (said or "").strip().partition("\n")
    ids = {c.get("id") for c in layout.get("items") or []}
    lines = [line for line in rest.splitlines() if line.strip()]
    bullets = [_BULLET.match(line) for line in lines]
    if not head or "#/notes/" in head or not lines or not all(bullets):
        return None
    return head if {int(b.group(1)) for b in bullets} <= ids else None


def _cell(value: object, kind: str) -> object:
    """A record's cell as the table shows it: a date as words, a list joined."""
    if kind == "date" and isinstance(value, str) and len(value) >= 10:
        try:
            day = date.fromisoformat(value[:10])
            return localised_days(f"{day.day} {day:%B %Y}")
        except ValueError:
            return value
    return ", ".join(map(str, value)) if isinstance(value, list) else value


def records_events(session: Session, result: dict, answer_text: str) -> list[dict]:
    """The `panel` events for a records answer's block, or none."""
    return _blocks(result, _records(session, result, answer_text))


def settle(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[str]:
    """The answer's layout, read from its full words; when it is the note cards of a list said in words too, the
    words come down to their lead line (L-chat-641), before grounding reads them, as the greeting trim does."""
    drawn = prepared["layout_events"] = layout_events(req.session, prepared, t.answer_text, named=req.body.open_note_id not in req.body.note_ids)  # an open note is asked about, not named
    drawn = drawn or sent(prepared)
    if not drawn and (ids := _listed_alone(t.tools_run)):
        drawn = prepared["layout_events"] = _blocks({}, _cards_of(req.session, ids))
    if short := lead(drawn[0]["layout"] if drawn else None, t.answer_text):
        t.answer_text, t.exact_grounding = short, []  # the rows' marks were offsets into the list
        yield _event({"type": "answer_final", "text": short})
