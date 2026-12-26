"""`edit_contacts`: add a contact and log a call, a meeting or a message against one (L-chat-1908, decision 75).

Both go through `repo/contacts.py`, as the Contacts tab does, so a contact said here and one typed there are one
write. Each result carries the Undo that takes it back (`delete`, `unlog`: the schema allows them so the Undo validates, and the description tells a model not to use them). A private
contact is never read or written from Chat. The composer's card (`contact_acts`) and a model's call share this."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.entry import contact_people, people_names
from tessellate.repo import Conflict, Invalid, NotFound, contacts, other_names
from tessellate.repo.contacts import DETAIL_KINDS

ACTIONS = ("add", "log", "nickname", "unnickname")
_UNDO_ONLY = ("delete", "unlog", "undo_name")


def find(session: Session, ref) -> dict:  # noqa: ANN001
    """The one public contact `ref` names (an exact name, else words of it); never a guess between two."""
    text = " ".join(str(ref or "").split()).casefold()
    if not text:
        raise ToolError("Say which contact: their name")
    called = lambda r: [n.casefold() for n in (r["name"] or "", *r["also_called"])]  # noqa: E731
    #: The private ones go before anything is compared: an answer that differs for one would say it is there.
    kept_back = contact_people.left_out(session)
    rows = [r for r in contacts.listing(session) if any(text in name for name in called(r)) and not kept_back(contacts.get(session, r["id"]))]
    rows = [r for r in rows if text in called(r)] or rows
    if not rows:
        raise ToolError(f"I found no contact called “{ref}”")
    if len(rows) > 1:
        raise ToolError(f"{len(rows)} contacts match “{ref}”: " + "; ".join(r["name"] for r in rows[:5]))
    return rows[0]


def _who(session: Session, ref) -> dict:  # noqa: ANN001
    """The person `ref` names, `{"contact": row}` or `{"entity": row}`: a contact first, else somebody the notes name."""
    try:
        return {"contact": contacts.get(session, find(session, ref)["id"])}
    except ToolError as exc:
        if not str(exc).startswith("I found no"):
            raise
    held = [e for e in people_names.holders(session, str(ref or "")) if e.kind in (None, "person")]
    if len(held) != 1:
        raise ToolError(f"I found no contact or person called “{ref}”")
    if (contact := other_names.contact_of(session, held[0])) is not None and other_names.is_sealed(session, contact):
        raise ToolError(f"I found no contact or person called “{ref}”")
    return {"entity": held[0]}


def nickname_of(session: Session, ref, name: str, setting: bool) -> tuple[str, str]:  # noqa: ANN001
    """(whose name it is to be, what to ask first): what the card says before `nickname` or `unnickname` runs."""
    who = _who(session, ref)
    row = next(iter(who.values()))
    have = other_names.of_contact(session, row) if "contact" in who else other_names.of_entity(session, row)
    has = people_names.folded(name) in {people_names.folded(n) for n in have}
    if setting and has:
        raise ToolError(f"{row.name} is already called {name}")
    if not setting and not has:
        raise ToolError(f"{name} isn't one of {row.name}'s other names")
    return row.name, other_names.asks(session, name, **who) if setting else ""


def _nickname(session: Session, args: dict) -> dict:
    """Give or take off an other name; the Undo is the name's own (`other_names.undo`)."""
    name, setting = str(args.get("name") or ""), args.get("action") == "nickname"
    who = _who(session, args.get("contact"))
    if setting:
        done = other_names.add(session, name, **who, anyway=bool(args.get("anyway")))
    else:
        done = other_names.remove(session, name, **who)
    row = next(iter(who.values()))
    out = {"id": row.id if "contact" in who else None, "also_called": done["also_called"],
           "label": f"ph:address-book {row.name[:50]} is {'also' if setting else 'no longer'} called {people_names.clean(name)}"}
    session.commit()
    return out if done["undo_id"] is None else {**out, "undo": {"tool": "edit_contacts", "arguments": {"action": "undo_name", "id": done["undo_id"]}}}


def _undo_name(session: Session, args: dict) -> dict:
    done = other_names.undo(session, int(args.get("id") or 0))
    session.commit()
    return {"id": None, "also_called": done["also_called"], "label": "ph:arrow-counter-clockwise Put the other names back"}


def _when(raw) -> datetime | None:  # noqa: ANN001
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw))
    except ValueError as exc:
        raise ToolError("when is a date like 2026-12-21") from exc


def _add(session: Session, args: dict) -> dict:
    name = " ".join(str(args.get("name") or "").split())
    if not name:
        raise ToolError("A contact needs a name")
    details = [{"kind": k, "value": str(args[k])} for k in DETAIL_KINDS if args.get(k)]
    made = contacts.create(session, name=name, description=str(args.get("description") or ""), details=details)
    session.commit()
    return {"id": made.id, "label": f"ph:address-book Added the contact “{made.name[:50]}”", "undo": {"tool": "edit_contacts", "arguments": {"action": "delete", "id": made.id}}}


def _log(session: Session, args: dict) -> dict:
    found = find(session, args.get("contact"))
    contact = contacts.get(session, found["id"])
    item = contacts.add_interaction(session, contact, at=_when(args.get("when")), text=str(args.get("text") or ""))
    session.commit()
    return {"id": contact.id, "interaction": item.id, "label": f"ph:address-book Logged it with “{contact.name[:50]}”",
            "undo": {"tool": "edit_contacts", "arguments": {"action": "unlog", "id": contact.id, "interaction": item.id}}}


def _edit_contacts(session: Session, args: dict) -> dict:
    action = str(args.get("action") or "").strip().lower()
    if action not in ACTIONS + _UNDO_ONLY:
        raise ToolError("action is one of: " + ", ".join(ACTIONS))
    try:
        if action == "add":
            return _add(session, args)
        if action == "log":
            return _log(session, args)
        if action in ("nickname", "unnickname"):
            return _nickname(session, args)
        if action == "undo_name":
            return _undo_name(session, args)
        contact = contacts.get(session, int(args.get("id") or 0))
        #: Read before the delete: a deleted row's attributes are gone once it is committed.
        gone, name = contact.id, contact.name[:50]
        if action == "unlog":
            contacts.remove_interaction(session, contact, int(args.get("interaction") or 0))
        else:
            contacts.delete(session, contact, unmade=True)
        session.commit()
        return {"id": gone, "label": f"ph:trash Took back the {'log line' if action == 'unlog' else 'contact'} for “{name}”"}
    except (Invalid, Conflict, NotFound) as exc:
        detail = getattr(exc, "detail", exc)
        raise ToolError(str(detail.get("message") if isinstance(detail, dict) else detail)) from exc


EDIT_CONTACTS = ToolSpec(
    "edit_contacts",
    "Add a contact, log a call or meeting, or nickname a person. A nickname is another name they go by; unnickname takes it off. delete, unlog and undo_name (with id) only take back what the others did.",
    {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(_UNDO_ONLY + ACTIONS)},
            "id": {"type": "integer"},
            "interaction": {"type": "integer"},
            "name": {"type": "string"},
            "contact": {"type": "string"},
            "text": {"type": "string"},
            "anyway": {"type": "boolean"},
            "when": {"type": "string"},
            "phone": {"type": "string"},
            "email": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["action"],
    },
    _edit_contacts,
)
