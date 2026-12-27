"""What a backup has besides notes, documents and files, for Look inside (L-general-4799): saved chats, links,
contacts, goals and lists, reminders on no note, and what a board shows.

Each kind says how it reads (`words`, what the list searches and Read shows), what makes it different now, and how one
comes back. Gone, a chat, a link and a reminder are the notebook folder's records (`entry/folder_rest.py`), written by
its own writer; a contact and a goal, which the folder leaves out, are made here. Different, the live row gets its old
words, and the answer carries the ones they replaced, which the app's Undo sends back through each kind's own route.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select

from tessellate.core import events
from tessellate.core.database import (
    Bookmark,
    Contact,
    ContactInteraction,
    ContactNote,
    Conversation,
    DocumentBookmark,
    EntryBookmark,
    Goal,
    Reminder,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
)
from tessellate.core.jsontext import json_dict
from tessellate.entry import folder_files, folder_rest
from tessellate.entry.import_spaces import place_in
from tessellate.entry.rows import _restore, _row, day_of
from tessellate.repo import bookmarks, contact_relations, contacts, goals

_LINK = ("url", "title", "note", "group_name", "tags")
_CONTACT = ("name", "description", "details", "fields", "birthday")


# --- how each one reads --------------------------------------------------------


def _chat_words(_session, row) -> str:  # noqa: ANN001
    return folder_rest.transcript("", row.messages).removeprefix("# \n").strip()


def _link_words(_session, row) -> str:  # noqa: ANN001
    return "\n\n".join(part for part in (row.url, row.note, row.tags and f"Tags: {row.tags}") if part)


def _reminder_words(_session, row) -> str:  # noqa: ANN001
    return "\n\n".join(part for part in (row.text, row.description, row.location) if part)


def details_of(row) -> list[dict]:  # noqa: ANN001
    """A contact's phones, addresses and links; the names a private one keeps beside them are its own."""
    return [detail for detail in folder_rest.dict_list(row.details) if detail.get("kind") in contacts.DETAIL_KINDS]


def _contact_words(session, row) -> str:  # noqa: ANN001
    lines = [f"- {d.get('label') or str(d.get('kind')).capitalize()}: {d.get('value')}" for d in details_of(row)]
    lines += [f"- {f.get('label')}: {f.get('value')}" for f in folder_rest.dict_list(row.fields)]
    lines += [f"- Birthday: {row.birthday}"] if row.birthday else []
    lines += [f"- {contact_relations.KINDS[kind][0]}: {other.name}" for other, kind in _links_of(session, row.id)]
    log = [f"- {item.at:%Y-%m-%d}: {item.text}" for item in log_of(session, row.id)]
    return "\n\n".join(part for part in (row.description, "\n".join(lines), "\n".join(log)) if part)


def _goal_words(session, row) -> str:  # noqa: ANN001
    return "\n".join(f"- [{'x' if item.done_at else ' '}] {item.text}" for item in goals.items_of(session, row.id))


def _links_of(session, contact_id: int) -> list[tuple[Contact, str]]:  # noqa: ANN001
    """(the other contact, what it is to this one) for each link; a private one's name is never read out."""
    out = []
    for row in contact_relations.of(session, contact_id):
        other_id, kind = contact_relations.read_from(row, contact_id)
        other = session.get(Contact, other_id)
        if other is not None and not other.is_private and kind in contact_relations.KINDS:
            out.append((other, kind))
    return out


def _links_lost(copy, row, here: int) -> list[tuple[Contact, str]]:  # noqa: ANN001
    """The backup's links these two no longer have; one said otherwise since is the newer word and stands."""
    lost = []
    for other, kind in _links_of(copy.then, row.id):
        there = copy.contact_here(other)
        if there is None or contact_relations.between(copy.now, here, there) is None:
            lost.append((other, kind))
    return lost


def link_again(copy, items: list) -> None:  # noqa: ANN001
    """The links of the contacts brought back, once all of them are here; each notes what it made, for the undo."""
    for item in items:
        made = item.more.setdefault("relations", [])
        for other, kind in _links_lost(copy, item.row, item.here):
            one, two = copy.now.get(Contact, item.here), copy.now.get(Contact, copy.contact_here(other) or 0)
            if two is not None and not (one.is_private or two.is_private):
                made.append(contact_relations.link(copy.now, one, two, kind).id)


def log_of(session, contact_id: int) -> list[ContactInteraction]:  # noqa: ANN001
    return list(session.scalars(select(ContactInteraction).where(ContactInteraction.contact_id == contact_id)
                                .order_by(ContactInteraction.at.desc(), ContactInteraction.id)))


# --- what makes one different --------------------------------------------------


def _link_differs(copy, row, live) -> bool:  # noqa: ANN001
    return any(getattr(row, name) != getattr(live, name) for name in _LINK)


def _reminder_differs(copy, row, live) -> bool:  # noqa: ANN001
    """Its words: a repeating one moves on by itself, and a snooze is not a loss."""
    return (row.text, row.description) != (live.text, live.description)


def _contact_differs(copy, row, live) -> bool:  # noqa: ANN001
    plain = [name for name in _CONTACT if name != "details"]
    said = any(getattr(row, name) != getattr(live, name) for name in plain) or details_of(row) != details_of(live)
    return said or bool(_log_lost(copy, row, live.id) or _links_lost(copy, row, live.id))


def _log_lost(copy, row, here: int) -> list[ContactInteraction]:  # noqa: ANN001
    has = {(item.at, item.text) for item in log_of(copy.now, here)}
    return [item for item in log_of(copy.then, row.id) if (item.at, item.text) not in has]


def _goal_differs(copy, row, live) -> bool:  # noqa: ANN001
    """Its title, or a step deleted or said otherwise; a step added or ticked since is progress."""
    return row.title != live.title or bool(_steps_lost(copy, row, live.id))


def _steps_lost(copy, row, here: int) -> list:  # noqa: ANN001
    has = {item.text for item in goals.items_of(copy.now, here)}
    return [item for item in goals.items_of(copy.then, row.id) if item.text not in has]


def _never(copy, row, live) -> bool:  # noqa: ANN001
    """A chat only grows: one still here has lost nothing the list could give back."""
    return False


# --- how one comes back --------------------------------------------------------


def _link_back(copy, row, live) -> dict:  # noqa: ANN001
    was = {**{name: getattr(live, name) for name in _LINK}, "tags": bookmarks.tag_list(live.tags)}
    bookmarks.update(copy.now, live.id, **{**{name: getattr(row, name) for name in _LINK}, "tags": bookmarks.tag_list(row.tags)})
    return {"was": was}


def _reminder_back(copy, row, live) -> dict:  # noqa: ANN001
    was = {"text": live.text, "description": live.description or ""}
    live.text, live.description = row.text, row.description
    return {"was": was}


def _contact_back(copy, row, live) -> dict:  # noqa: ANN001
    def words(one) -> dict:  # noqa: ANN001
        return {"name": one.name, "description": one.description, "birthday": one.birthday,
                "details": details_of(one), "fields": folder_rest.dict_list(one.fields)}

    was = words(live)
    contacts.update(copy.now, live, words(row))
    return {"was": was, "log": _log_in(copy, _log_lost(copy, row, live.id), live)}


def _log_in(copy, items: list[ContactInteraction], contact: Contact) -> list[int]:  # noqa: ANN001
    made = []
    for item in items:
        noted = copy.then.scalars(select(ContactNote.entry_id).where(ContactNote.interaction_id == item.id))
        here = [copy.idmap[at] for at in noted if at in copy.idmap]
        made.append(contacts.add_interaction(copy.now, contact, at=item.at, text=item.text, note_ids=here).id)
    return made


def _goal_back(copy, row, live) -> dict:  # noqa: ANN001
    was = goals.whole(copy.now, live)
    now = {item.id: item for item in goals.items_of(copy.now, live.id)}
    goals.update(copy.now, live.id, title=row.title)
    for step in _steps_lost(copy, row, live.id):
        mine = now.get(step.id)
        if mine is not None and day_of(mine.created_at) == day_of(step.created_at):
            goals.update_item(copy.now, live.id, mine.id, text=step.text)
        else:
            goals.add_item(copy.now, live, step.text, step.done_at is not None)
    return {"was": was}


def make_contact(copy, row, spaces: dict, made: dict) -> int | None:  # noqa: ANN001
    """A contact that is gone, with its log, in its own space and pointing at the person the notes name now."""
    contact = Contact()
    _restore(contact, _row(row, set()), {"id", "workspace_id", "entity_id", "made_entity_id"})
    if not place_in(copy.now, contact, {"space": spaces.get(row.workspace_id)}, made, []):
        return None
    contacts.put_back(copy.now, contact)
    _log_in(copy, log_of(copy.then, row.id), contact)
    contact.updated_at = row.updated_at
    copy.now.flush()
    return contact.id


def make_goal(copy, row, spaces: dict, made: dict) -> int | None:  # noqa: ANN001
    """A goal or list that is gone, with its steps and the notes linked to it, under its own id and in its own space."""
    space: object = None
    if row.workspace_id:  # decided before it is written, so a private space's goal is sealed by its first write
        probe = Goal()
        if not place_in(copy.now, probe, {"space": spaces.get(row.workspace_id)}, made, []):
            return None
        space = probe.__dict__.get("workspace_id", goals.HERE)
    whole = goals.whole(copy.then, row)
    alive = set(copy.now.scalars(select(Reminder.id).where(Reminder.id.in_([i["reminder_id"] for i in whole["items"] if i["reminder_id"]]))))
    steps = [{**item, "reminder_id": item["reminder_id"] if item["reminder_id"] in alive else None} for item in whole["items"]]
    links = [{**link, "entry_id": copy.idmap[link["entry_id"]]} for link in whole["links"] if link["entry_id"] in copy.idmap]
    return goals.create(copy.now, whole["title"], whole["kind"], whole["target_date"], steps, whole["term"], whole["repeat"],
                        whole["period_start"], whole["history"], restore={**whole, "links": links}, space=space).id


@dataclass(frozen=True)
class Kind:
    """One kind of row: its table, how it reads, what makes it different now, and how one comes back."""

    model: type
    title: Callable
    words: Callable
    differs: Callable
    back: Callable | None = None
    make: Callable | None = None  # None: the folder's writer makes it


_GOAL = Kind(Goal, lambda row: row.title, _goal_words, _goal_differs, _goal_back, make_goal)
KINDS = {
    "chat": Kind(Conversation, lambda row: row.title or "Chat", _chat_words, _never),
    "bookmark": Kind(Bookmark, lambda row: row.title or row.url, _link_words, _link_differs, _link_back),
    "contact": Kind(Contact, lambda row: row.name, _contact_words, _contact_differs, _contact_back, make_contact),
    "goal": _GOAL,
    "list": _GOAL,
    "reminder": Kind(Reminder, lambda row: row.text, _reminder_words, _reminder_differs, _reminder_back),
}


def rows(session, kind: str) -> list:  # noqa: ANN001
    """Every row of a kind, the newest first; a note's or a document's reminder comes back with it."""
    model = KINDS[kind].model
    query = select(model).order_by(model.created_at.desc(), model.id.desc())
    if model is Reminder:
        query = query.where(Reminder.entry_id.is_(None), Reminder.document_id.is_(None), Reminder.deleted_at.is_(None))
    if model is Goal:
        query = query.where(Goal.kind == kind)
    return list(session.scalars(query))


def records(then, gone: dict[str, set[int]], spaces: dict) -> dict[str, list[dict]]:  # noqa: ANN001
    """The chats, reminders and links asked for, as the folder's writer takes them."""
    def of(model, kind: str) -> list:  # noqa: ANN001
        return list(then.scalars(select(model).where(model.id.in_(gone.get(kind) or set())).order_by(model.id)))

    notes = folder_files.partners(then, EntryBookmark, "entry_id")
    documents = folder_files.partners(then, DocumentBookmark, "document_id")
    return {
        "chats": [{**folder_rest.record(row, spaces), "forked_from_id": row.forked_from_id} for row in of(Conversation, "chat")],
        "reminders": [folder_rest.record(row, spaces) for row in of(Reminder, "reminder")],
        "bookmarks": [{**folder_rest.record(row, spaces), "notes": notes.get(row.id, []), "documents": documents.get(row.id, [])}
                      for row in of(Bookmark, "bookmark")],
    }


# --- a board's canvas ----------------------------------------------------------

#: The kinds of item, as a board's history keys them (`api/routes_board_history.py`).
_ITEMS = (("node", WhiteboardNode, events.node_state), ("sketch", WhiteboardSketch, events.sketch_state),
          ("object", WhiteboardObject, events.object_state))


def canvas(session, board_id: int) -> dict[str, dict]:  # noqa: ANN001
    """What a board shows: `kind:id` to the item's whole state as its history holds it, a private board's opened."""
    return {f"{kind}:{row.id}": {**state(row), **{name: getattr(row, name) for name in ("data", "comments") if hasattr(row, name)}}
            for kind, model, state in _ITEMS for row in session.scalars(select(model).where(model.board_id == board_id))}


def canvas_here(states: dict[str, dict], idmap: dict[int, int]) -> dict[str, dict]:
    """The backup's canvas with its cards on the notes as they are here; a card whose note is not here is left out."""
    out = {}
    for key, state in states.items():
        if key.startswith("node:"):
            if state["entry_id"] not in idmap:
                continue
            state = {**state, "entry_id": idmap[state["entry_id"]]}
        out[key] = state
    return out


def same_canvas(then: dict[str, dict], now: dict[str, dict]) -> bool:
    """Whether two canvases show the same. Items made again have new ids, so none is compared: what an item names
    (its parent, a connector's two ends) is held by what that one shows."""
    return _shown(then) == _shown(now)


def _shown(states: dict[str, dict]) -> list[str]:
    alone = {key: json.dumps({**state, "board_id": None, "parent_id": None, "data": _data(state) if "data" in state else None},
                             sort_keys=True, default=str) for key, state in states.items()}
    out = []
    for key, state in states.items():
        data = _data(state)
        ends = [alone.get(f"{data.get(f'{side}Kind') or 'node'}:{data[f'{side}Id']}") for side in ("source", "target") if data.get(f"{side}Id") is not None]
        if ends:
            plain = {**state, "board_id": None, "data": {name: value for name, value in data.items() if name not in ("sourceId", "targetId")}}
            out.append(json.dumps([plain, ends], sort_keys=True, default=str))
        else:
            out.append(json.dumps([alone[key], alone.get(f"object:{state.get('parent_id')}")]))
    return sorted(out)


def _data(state: dict) -> dict:
    return json_dict(state.get("data"))


def canvas_words(states: dict[str, dict]) -> str:
    """What is written on it, for the search and Read."""
    said = [_data(state).get(name) for state in states.values() for name in ("content", "label", "title")]
    return "\n\n".join(words for words in said if isinstance(words, str) and words.strip())
