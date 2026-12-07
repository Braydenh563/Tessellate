"""`object_history`: when a thing was made and every time it changed (L-chat-381).

"How many times did I edit the Harbor roadmap board", "when was the Signup flow
diagram last changed", "what changed in the Harbor launch plan since 1
November": the edit side of the notebook, for any kind. A person's edits are
the audit log's `edited` and `placed` rows (what was written, who by) and the
revision tables the editors keep (`EntryRevision`, `DocumentRevision`); both are
read and an edit seen by both counts once. A note's change is shown as the
lines added and removed, clipped, so the answer can say what changed and not
only when.
"""

from __future__ import annotations

import difflib

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from tessellate.ai.tools import windows
from tessellate.ai.tools._common import ToolError, _clip, _readable
from tessellate.ai.tools.everything import _Item, _naive, gather, kind_of, on
from tessellate.core.database import Entry, EntryRevision
from tessellate.core.database_models_more import AuditLog, Document, DocumentRevision, WhiteboardNode, WhiteboardObject

#: Edits shown, newest first, and the characters of changed text kept per edit.
MAX_EVENTS = 12
CHANGE_CHARS = 160
#: Two records of one edit (an audit row and a revision) land within this.
SAME_EDIT_SECONDS = 5

_AUDIT_TYPES = {
    "note": ("entry",), "meeting": ("entry",), "board": ("board", "entry"), "map": ("board", "entry"),
    "document": ("document",), "diagram": ("document",), "code": ("document",), "deck": ("document",),
    "file": ("attachment",), "image": ("media_upload", "media"), "audio": ("media_upload", "media"),
    "recording": ("recording",), "reminder": ("reminder",), "goal": ("goal",),
}
#: Audit actions that are a change to what the thing holds (the rest, a pin or a filing, are listed but not counted).
_EDIT_ACTIONS = {"edited", "placed", "updated", "renamed", "moved", "restored", "imported"}


def _lines_changed(before: str, after: str) -> dict:
    """The lines an edit added and removed, each clipped, never the whole text."""
    old, new = (before or "").splitlines(), (after or "").splitlines()
    added, removed = [], []
    for line in difflib.unified_diff(old, new, lineterm="", n=0):
        if line.startswith(("+++", "---", "@@")) or not line[1:].strip():
            continue
        (added if line[0] == "+" else removed).append(_clip(line[1:].strip(), CHANGE_CHARS))
    out = {}
    if added:
        out["added"] = added[:3]
    if removed:
        out["removed"] = removed[:3]
    return out


def _audit(session: Session, kind: str, row_id: int) -> list[dict]:
    types = _AUDIT_TYPES.get(kind, ())
    clauses = [(AuditLog.entity_type.in_(types)) & (AuditLog.entity_id == row_id)] if types else []
    if kind in ("board", "map"):
        #: A card placed on a board is logged against the card; the board is in its detail.
        clauses.append((AuditLog.entity_type == "whiteboard_node") & AuditLog.detail.like(f"% on board {row_id}"))
    if not clauses:
        return []
    out = []
    for row in session.scalars(select(AuditLog).where(or_(*clauses)).order_by(AuditLog.created_at)):
        if row.action == "created":
            continue
        payload = row.payload if isinstance(row.payload, dict) else {}
        before, after = (payload.get("before") or {}), (payload.get("after") or {})
        event = {"at": _naive(row.created_at), "action": row.action, "by": row.actor or "user", "counted": row.action in _EDIT_ACTIONS}
        if row.entity_type == "whiteboard_node":
            event["what"] = _clip(row.detail or "placed a card", 80)
        elif "content" in before or "content" in after:
            event.update(_lines_changed(str(before.get("content") or ""), str(after.get("content") or "")))
        elif row.detail:
            event["what"] = _clip(row.detail, 80)
        out.append(event)
    return out


def _revisions(session: Session, kind: str, row_id: int) -> list[dict]:
    """Edits only a revision row remembers: the text before each, so the change is the next text against it."""
    if kind in ("note", "meeting"):
        rows = list(session.scalars(select(EntryRevision).where(EntryRevision.entry_id == row_id).order_by(EntryRevision.created_at)))
        now_text = _readable(session.get(Entry, row_id)) if rows else ""
    elif kind in ("document", "diagram", "code", "deck"):
        rows = list(session.scalars(select(DocumentRevision).where(DocumentRevision.document_id == row_id).order_by(DocumentRevision.created_at)))
        doc = session.get(Document, row_id)
        now_text = (doc.content if doc else "") or ""
    else:
        return []
    out = []
    for n, rev in enumerate(rows):
        after = rows[n + 1].content if n + 1 < len(rows) else now_text
        out.append({"at": _naive(rev.created_at), "action": "edited", "by": "user", "counted": True, **_lines_changed(rev.content or "", after or "")})
    return out


def _board_changes(session: Session, row_id: int) -> list[dict]:
    """A board's cards and drawings, from their own stamps, for a board the audit log has no rows for."""
    out = [{"at": _naive(n.created_at), "action": "placed", "by": "user", "counted": True, "what": "placed a card"} for n in session.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == row_id))]
    out += [{"at": _naive(o.updated_at or o.created_at), "action": "edited", "by": "user", "counted": True, "what": f"changed a {o.kind}"} for o in session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == row_id))]
    return out


def _merged(*sources: list[dict]) -> list[dict]:
    """Every source's events, an edit two sources both saw kept once (the richer one)."""
    events: list[dict] = []
    for source in sources:
        for event in source:
            twin = next((e for e in events if e["counted"] and event["counted"] and e["at"] and event["at"] and abs((e["at"] - event["at"]).total_seconds()) <= SAME_EDIT_SECONDS), None)
            if twin is None:
                events.append(event)
            elif len(event) > len(twin):
                twin.update({k: v for k, v in event.items() if k not in twin})
    return sorted((e for e in events if e["at"] is not None), key=lambda e: e["at"])


def _target(session: Session, args: dict) -> _Item:
    kind = kind_of(args.get("kind"))
    raw_id = args.get("id")
    title = " ".join(str(args.get("title") or args.get("name") or "").lower().split())
    if raw_id not in (None, ""):
        try:
            row_id = int(raw_id)
        except (TypeError, ValueError):
            raise ToolError("id must be the number a list tool gave you.") from None
        if not kind:
            raise ToolError("kind is required with an id: ids are numbered per kind. Pass title instead if you only have a name.")
        found = [i for i in gather(session, {kind}) if i.id == row_id]
    elif title:
        words = title.split()
        found = [i for i in gather(session, {kind} if kind else set()) if all(w in i.title.lower() for w in words)]
        found.sort(key=lambda i: (i.title.lower() != title, -(i.latest().timestamp() if i.latest() else 0)))
    else:
        raise ToolError("Pass title (a name) or kind and id.")
    if not found:
        raise ToolError("Nothing in the notebook matches that; list_everything or search finds the name.")
    return found[0]


def _object_history(session: Session, args: dict) -> dict:
    """When a thing was made, how many times it was edited and when: any kind, by name or by kind and id."""
    item = _target(session, args)
    kind = item.kind
    events = _merged(_audit(session, kind, item.id), _revisions(session, kind, item.id), _board_changes(session, item.id) if kind in ("board", "map") else [])
    edits = [e for e in events if e["counted"]]
    since, until = args.get("since"), args.get("until")
    shown = [e for e in events if windows.inside([e["at"]], since, until)] if (since or until) else events
    in_window = [e for e in shown if e["counted"]]
    last = edits[-1]["at"] if edits else item.edited
    day = lambda at: on(at)  # noqa: E731
    rows = []
    for e in reversed(shown[-MAX_EVENTS:]):
        rows.append({"on": day(e["at"]), "at": e["at"].isoformat(), "action": e["action"], "by": e["by"], **{k: e[k] for k in ("added", "removed", "what") if k in e}})
    if edits:
        said = f"edited {len(edits)} time{'' if len(edits) == 1 else 's'}, last on {day(last)}"
    else:
        said = "never edited since it was made"
    result = {
        "kind": kind, "id": item.id, "title": item.title,
        "made": day(item.made), "made_at": item.made.isoformat() if item.made else None,
        "edit_count": len(edits), "last_edited": day(last) if last else None,
        "summary": f"“{item.title}” was made on {day(item.made)} and {said}.",
        "events": rows,
        "label": f"ph:clock-counter-clockwise Read the history of “{_clip(item.title, 40)}”",
    }
    if since or until:
        result["edits_in_window"] = len(in_window)
        result["window"] = windows.said(since, until)
    if len(shown) > MAX_EVENTS:
        result["note_to_model"] = f"Showing the newest {MAX_EVENTS} of {len(shown)} events."
    return result

