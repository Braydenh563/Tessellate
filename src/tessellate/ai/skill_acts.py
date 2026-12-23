"""The shipped skills that change things, run with no model (L-general-3100): pin the chats returned to,
archive untouched notes, fix links. Each reads off the notebook and puts one act card with a tick per
change, so nothing happens until Confirm."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import commands, lexical_filing, realise, starter_acts
from tessellate.core.database import Entry, EntryLink

#: A chat of this many turns is one that was gone back to.
PIN_TURNS = 4
#: The most rows one card offers.
CARD_ROWS = 10
#: When the span names no number.
STALE_DAYS = 90

_SPAN = re.compile(r"(\d+|an?|one|two|three|four|five|six|nine|twelve)?\s*(day|week|month|year)", re.I)
_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "nine": 9, "twelve": 12}
_UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}


def _card(label: str, steps: list[dict], items: list[str]) -> list[dict]:
    return [{"type": "answer", "delta": commands._confirm(label)}, commands._card(label, steps, items=items, pick=True)]


def _said(line: str) -> list[dict]:
    return [{"type": "answer", "delta": line}]


def days_in(span: str) -> int:
    """"3 months" is 90, "a year" 365, "45" 45; `STALE_DAYS` when it names neither."""
    found = _SPAN.search(span or "")
    if found:
        number = (found.group(1) or "1").lower()
        return (int(number) if number.isdigit() else _NUMBERS[number]) * _UNIT_DAYS[found.group(2).lower()]
    bare = re.search(r"\d+", span or "")
    return int(bare.group()) if bare else STALE_DAYS


def _pin_chats(session: Session, inputs: dict) -> list[dict]:
    from tessellate.ai import tools

    chats = tools.execute_tool(session, "search_chat_history", {"sort": "turns", "limit": 200}).get("chats") or []
    chosen = [c for c in chats if not c["pinned"] and c["turns"] >= PIN_TURNS][:CARD_ROWS // 2]
    if not chosen:
        return _said(f"No unpinned chat has {PIN_TURNS} turns or more, so none stands out. I pinned nothing.")
    steps = [{"name": "pin_note", "arguments": {"chat_id": c["id"], "pinned": True}} for c in chosen]
    items = [f"{c['title']} ({realise.count_noun(c['turns'], 'turn')})" for c in chosen]
    return _card(f"Pin {realise.count_noun(len(chosen), 'chat')} you went back to most", steps, items)


def _archive_stale(session: Session, inputs: dict) -> list[dict]:
    from tessellate.ai import tools

    days = days_in(str(inputs.get("span") or ""))
    found = tools.execute_tool(session, "find_stale_notes", {"days": days})
    notes = (found.get("notes") or [])[:CARD_ROWS]
    if not notes:
        return _said(f"Nothing has gone untouched for {realise.count_noun(days, 'day')}. I archived nothing.")
    steps = [{"name": "archive_note", "arguments": {"note_ids": [n["id"]], "archived": True}} for n in notes]
    items = [f"{n['title']} (last touched {n['last_touched']})" for n in notes]
    total = found.get("total_stale", len(notes))
    more = f" of {total}, oldest first," if total > len(notes) else ""
    return _card(f"Archive {realise.count_noun(len(notes), 'note')}{more} untouched for {realise.count_noun(days, 'day')}", steps, items)


def _unfounded(session: Session) -> list[tuple[Entry, Entry]]:
    """Linked notes with not one word in common, neither written with a [[link]]."""
    entries = {e.id: e for e in session.scalars(starter_acts._listed())}
    pairs = []
    for link in session.scalars(select(EntryLink).order_by(EntryLink.id)):
        a, b = entries.get(link.source_entry_id), entries.get(link.target_entry_id)
        if a is None or b is None or "[[" in (a.content or "") + (b.content or ""):
            continue
        first, second = set(lexical_filing.tokens(a.content or "")), set(lexical_filing.tokens(b.content or ""))
        if first and second and not first & second:
            pairs.append((a, b))
    return pairs


def _fix_links(session: Session, inputs: dict) -> list[dict]:
    wrong = _unfounded(session)[:CARD_ROWS]
    entries = session.scalars(starter_acts._listed().order_by(Entry.id.desc()).limit(starter_acts.LINK_SCAN)).all()
    missing = starter_acts._best_pairs(entries, starter_acts._vectors(entries), starter_acts._linked(session))
    steps = [{"name": "unlink_notes", "arguments": {"note_id": a.id, "other_note_id": b.id}} for a, b in wrong]
    items = [f"Unlink {commands._item(a)} and {commands._item(b)} (no words in common)" for a, b in wrong]
    steps += [{"name": "link_notes", "arguments": {"note_id": a.id, "other_note_id": b.id}} for _, a, b, _shared in missing]
    items += [f"Link {starter_acts.pair_line(*pair)}" for pair in missing]
    if not steps:
        return _said("Every link joins notes that share a word, and no unlinked pair shares enough. I changed nothing.")
    return _card(f"Fix links: remove {len(wrong)}, add {len(missing)}", steps, items)


ACTS = {"pin_chats": _pin_chats, "archive_stale": _archive_stale, "fix_links": _fix_links}


def events(session: Session, what: str, inputs: dict | None) -> list[dict]:
    return ACTS[what](session, inputs or {})
