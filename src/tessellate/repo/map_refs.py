"""The mind map nodes that stand for a note, a document, a file or a bookmark, when that thing is deleted for good
(L-general-3331): each stayed a reference to nothing, whose label fell back to words kept on the node, a private note's
included, and pressing it opened nothing. It becomes an ordinary topic of the same name, in its place, its branch with it."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import first_line
from tessellate.core.database import Attachment, Entry, WhiteboardObject

#: What a private thing's node says, as the map says it while the thing is there (`wb_tree._note_reference_label`).
PRIVATE = {"note": "Private note", "document": "Private document", "file": "Private file"}


def let_go(session: Session, kind: str, names: dict[int, str]) -> int:
    """Nodes of `kind` that point at `names`' ids become topics of those names. How many. Flushes nothing itself."""
    if not names:
        return 0
    done = 0
    for node in session.scalars(select(WhiteboardObject).where(WhiteboardObject.kind == kind)):
        try:
            data = json.loads(node.data or "{}")
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("ref_id") not in names:
            continue
        name = names[data.pop("ref_id")]
        data["content"] = name or data.get("content") or f"Deleted {'bookmark' if kind == 'link' else kind}"
        node.kind, node.data = "topic", json.dumps(data)
        done += 1
    return done


def let_go_of_notes(session: Session, entries: list[Entry]) -> None:
    """The nodes for notes about to go, and for the files on them."""
    from tessellate.entry import manager_text

    names = {}
    for entry in entries:
        words = "" if entry.is_private else manager_text.readable_content(entry)
        names[entry.id] = PRIVATE["note"] if entry.is_private else manager_text.extract_title(words) or first_line.of(words)[:80]
    let_go(session, "note", names)
    private = {entry.id for entry in entries if entry.is_private}
    files = session.execute(select(Attachment.id, Attachment.entry_id, Attachment.filename).where(Attachment.entry_id.in_(list(names))))
    let_go(session, "file", {i: PRIVATE["file"] if note in private else name for i, note, name in files})
