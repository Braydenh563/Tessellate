"""The read tool for "how are these two notes related": the chain between them (§9).

Moved from `tool_read.py` (module line cap); the body is unchanged. Imports run
one way: this file reads `tool_read`'s preview width, never the other way round.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, _clip, _readable, _require_note
from tessellate.ai.tools.tool_read import GRAPH_PREVIEW_CHARS, _named
from tessellate.core import mcp_scope
from tessellate.core.database import Entry
from tessellate.entry import manager, paths
from tessellate.entry.properties import strip as strip_properties


def _mentions(index, one: int, other: int) -> bool:
    """Whether note `one` says note `other`'s title ("a cat named Mossy" in Priya's note)."""
    title = _clip(strip_properties(_readable(index.entries[other])).lstrip(), 60).splitlines()[0].strip("# ").strip()
    text = strip_properties(_readable(index.entries[one]))
    return len(title) >= 3 and re.search(rf"(?<!\w){re.escape(title)}(?!\w)", text.split("\n", 1)[-1], re.I) is not None


def _by_name(index, source: int, target: int) -> list | None:
    """One hop when either note names the other, so "connected" counts a mention (L-chat-339)."""
    if source in index.entries and target in index.entries and (_mentions(index, source, target) or _mentions(index, target, source)):
        return [paths.Step(source, target, "mention", "mentions", 1.0)]
    return None


def _path_between(session: Session, args: dict) -> dict:
    """"How are these two related?", the chain, not the neighbourhood (§9).

    `related_notes` answers "what is near this note". This answers "what joins
    these two", which the model could previously only attempt by walking one
    note's neighbourhood, then another's, and eyeballing the overlap, three
    rounds and a guess for something the notebook knows exactly.

    Private notes are not in the graph this searches (`include_private=False`).
    The model may not read one, so a route *through* one would put a preview it
    is barred from into an answer, and a route *to* one would hand it an id it
    cannot open.

    The failure case is written out as prose deliberately. "No path" with no
    reason invites the model to invent one, the notebook's most-used tag being
    ignored is exactly the kind of thing it would otherwise explain away.
    """
    source = _require_note(session, args, "note_id")
    target = _require_note(session, args, "other_note_id")
    scoped = mcp_scope.current.get()
    #: A scoped token's graph holds only its own notes, so no route runs through one outside it.
    index = paths.build(session, include_private=False) if scoped is None else paths.build(session, entries=[e for e in session.scalars(select(Entry).where(Entry.id.in_(scoped)))])

    if source.id == target.id:
        raise ToolError("Those are the same note, pick two different ones.")
    chain = paths.find(index, source.id, target.id) or _by_name(index, source.id, target.id)
    if chain is None:
        both_connected = all(
            paths.degree(index, note.id) > 0 for note in (source, target)
        )
        return {
            "found": False,
            "from": source.id,
            "to": target.id,
            "label": f"ph:prohibit No path between {_named(source)} and {_named(target)}",
            "note": (
                "These two notes are not connected, not by a link, not by a "
                "reply, and not by a shared tag, within "
                f"{paths.MAX_PATH_HOPS} steps. "
                + (
                    "Both are connected to other notes, just not to each other. "
                    if both_connected
                    else "At least one of them is connected to nothing at all. "
                )
                + "Say so plainly rather than describing a connection you "
                "cannot see; use link_notes if the user wants them joined up."
            ),
        }

    hops = [
        {
            "from": step.source,
            "to": step.target,
            "how": step.how,
            # The words the answer should use. A step's kind is what the model
            # must not get wrong: reporting a shared tag as "you linked these"
            # is the same class of mistake as claiming a write that never
            # happened (§35B), one degree quieter.
            "kind": step.kind,
        }
        for step in chain
    ]
    order = [source.id] + [step.target for step in chain]
    return {
        "found": True,
        "from": source.id,
        "to": target.id,
        "hops": len(chain),
        # Not `_graph_summary`: its `how`/`hops` fields answer "how far is this
        # from the note you asked about", which on a path is said by the
        # position in the list and by the step beside it.
        "path": [
            {
                "id": note_id,
                "preview": _clip(
                    strip_properties(_readable(index.entries[note_id])).lstrip(), GRAPH_PREVIEW_CHARS
                ),
                "category": manager.category_name_for(session, index.entries[note_id]),
            }
            for note_id in order
        ],
        "steps": hops,
        "label": (
            f"ph:path {len(chain)} step{'' if len(chain) == 1 else 's'} from "
            f"#{source.id} to #{target.id}"
        ),
        "how_to_read_more": (
            "Each step says how the two notes are joined: a link somebody made, "
            "a reply thread, or a tag they share. Describe the chain in that "
            "order and name the notes by their text, not only by id."
        ),
    }
