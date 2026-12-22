"""`edit_contacts`: add a contact and log a call, a meeting or a message against one (L-chat-1908, decision 75).

Both go through `repo/contacts.py`, as the Contacts tab does, so a contact said here and one typed there are one
write. Each result carries the Undo that takes it back (`delete`, `unlog`: the schema allows them so the Undo validates, and the description tells a model not to use them). A private
contact is never read or written from Chat. The composer's card (`contact_acts`) and a model's call share this."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.repo import Conflict, Invalid, NotFound, contacts

ACTIONS = ("add", "log")
_UNDO_ONLY = ("delete", "unlog")
DETAIL_KINDS = ("phone", "email", "address", "link")


def find(session: Session, ref) -> dict:  # noqa: ANN001
    """The one public contact `ref` names (an exact name, else words of it); never a guess between two."""
    text = " ".join(str(ref or "").split()).casefold()
    if not text:
        raise ToolError("Say which contact: their name")
    called = lambda r: [n.casefold() for n in (r["name"] or "", *r["also_called"])]  # noqa: E731
    rows = [r for r in contacts.listing(session) if any(text in name for name in called(r))]
    rows = [r for r in rows if text in called(r)] or rows
    if not rows:
        raise ToolError(f"I found no contact called “{ref}”")
    if len(rows) > 1:
        raise ToolError(f"{len(rows)} contacts match “{ref}”: " + "; ".join(r["name"] for r in rows[:5]))
    if rows[0]["is_private"]:
        raise ToolError(f"“{rows[0]['name']}” is private, so Chat leaves it alone")
    return rows[0]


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
        contact = contacts.get(session, int(args.get("id") or 0))
        #: Read before the delete: a deleted row's attributes are gone once it is committed.
        gone, name = contact.id, contact.name[:50]
        if action == "unlog":
            contacts.remove_interaction(session, contact, int(args.get("interaction") or 0))
        else:
            contacts.delete(session, contact)
        session.commit()
        return {"id": gone, "label": f"ph:trash Took back the {'log line' if action == 'unlog' else 'contact'} for “{name}”"}
    except (Invalid, Conflict, NotFound) as exc:
        raise ToolError(str(getattr(exc, "detail", exc))) from exc


EDIT_CONTACTS = ToolSpec(
    "edit_contacts",
    "Add a contact, or log a call or meeting against one. delete and unlog (with id) only take back what add and log made.",
    {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(_UNDO_ONLY + ACTIONS)},
            "id": {"type": "integer"},
            "interaction": {"type": "integer"},
            "name": {"type": "string"},
            "contact": {"type": "string"},
            "text": {"type": "string"},
            "when": {"type": "string"},
            "phone": {"type": "string"},
            "email": {"type": "string"},
            "description": {"type": "string"},
        },
        "required": ["action"],
    },
    _edit_contacts,
)
