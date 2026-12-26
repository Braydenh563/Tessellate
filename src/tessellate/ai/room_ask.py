"""What is still to do about one name, asked in words: "what do I still need for the seed library".

The notes' own reader picked sentences by their words and answered with a drawer and a hinge that had come, beside a page
that listed four things to do. The answer is that page's list (`room_items.open_items`), each line sourced to the line of its note."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import realise, room_items, rooms
from tessellate.ai.composer_study import Reply
from tessellate.core import clock, deps
from tessellate.core.config import on_users_clock
from tessellate.core.database import Entity
from tessellate.entry import people_names
from tessellate.repo import entities as entities_repo

_ABOUT = r"(?:for|on|with|from|about|in) (?:the |my |our )?(?P<name>.+)"
#: "what do I still need for X", "what's still needed for X", "what is left to do on X", "what's outstanding for X".
_NEEDS = re.compile(rf"^(?:so |and )?what(?: else)?(?: do (?:i|we)|(?:['’]s| is| are)?)(?: still| also)? need(?:ed)?(?: to (?:do|get|finish))?(?: still)? {_ABOUT}$", re.I)
_LEFT = re.compile(
    rf"^(?:so |and )?what(?:['’]s| is| are)?(?: things?| tasks?| items?)?(?: is| are)?(?: still)?"
    rf" (?:open|left(?: to (?:do|get|finish))?|outstanding|remaining|not done|to do)(?: still)? {_ABOUT}$", re.I)
#: Lines shown; the rest are counted, and the page has them all.
SHOWN = 12


def _named(session: Session, name: str, needs: bool) -> Entity | None:
    """The name's own page, or one as it would be if opened: a name of two words or more, asked for what it needs. One
    common word with no page ("dinner") is left to the notes."""
    found = people_names.survivor(session, people_names.holder(session, name))
    return found or (Entity(name=name) if needs and " " in name else None)


def _line(item: dict, now: datetime) -> str:
    due = item.get("due_at")
    when = ""
    if due:
        at = on_users_clock(deps.get_config(), clock.aware_utc(datetime.fromisoformat(due))).replace(tzinfo=None)
        when = f", {'was due' if at < now else 'due'} {realise.say_day(at.date(), now.date())}"
    return f"- {item['text']}{when}"


def answer(session: Session, question: str, now: datetime) -> Reply | None:
    """The open items of the name asked about, or None when nothing of that name is open: the notes may say more."""
    asked = " ".join((question or "").split()).rstrip("?!. ")
    needs = _NEEDS.match(asked)
    found = needs or _LEFT.match(asked)
    name = people_names.clean(found["name"]) if found else ""
    entity = _named(session, name, bool(needs)) if name else None
    if entity is None:
        return None
    holds, says = rooms.reader(session, entity)
    note_ids = rooms.note_ids(session, entity, holds, says, entities_repo.visible_note_ids(session))
    notes = entities_repo.notes_by_ids(session, note_ids)
    parts = rooms.gather(session, entity, set(note_ids), holds, says)
    names = people_names.Names(people_names.names_of(entity), entity.kind in (None, "person"))
    items = room_items.open_items(session, entity, notes, names, parts)
    if not items:
        return None
    head = f"{realise.count_noun(len(items), 'thing').capitalize()} {'is' if len(items) == 1 else 'are'} still open for {entity.name}:"
    lines = realise.capped([_line(item, now) for item in items], SHOWN)
    cites = [{"note_id": item["entry_id"], "sentence": item["text"]} for item in items[:SHOWN] if item["entry_id"]]
    return Reply("\n".join([head, "", *lines]), cites=cites)
