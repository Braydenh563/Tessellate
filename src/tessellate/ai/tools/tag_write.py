"""The tools that rename or remove a tag across every note (moved from `tool_write.py` for its line cap)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError
from tessellate.entry.tagnames import normalise_tags
from tessellate.repo import library_meta
from tessellate.repo import tags as tags_repo


def _rename_tag(session: Session, args: dict) -> dict:
    try:
        changed = len(tags_repo.rename(session, [str(args["old"])], str(args["new"])))
        library_meta.retag_everywhere(session, [str(args["old"])], normalise_tags([str(args["new"])])[0])
        session.commit()
    except ValueError as exc:
        # A blank new name: told to the model as a tool error it can fix,
        # not raised as a crash of the whole turn.
        raise ToolError(str(exc)) from exc
    return {
        "entries_changed": changed,
        "label": f"ph:tag Renamed tag “{args['old']}” → “{args['new']}” ({changed} notes)",
        "undo": {"tool": "rename_tag", "arguments": {"old": str(args["new"]), "new": str(args["old"])}},
    }


def _delete_tag(session: Session, args: dict) -> dict:
    name = str(args["name"])
    held = tags_repo.remove(session, [name])
    session.commit()
    return {"entries_changed": len(held), "label": f"ph:tag Removed the tag “{name}” from {len(held)} notes", **tags_repo.put_back(held, name)}
